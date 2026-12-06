"""Optional Devnet achievement receipts. Mount before the catch-all static route."""
import asyncio
import base64
import json
import os
import uuid
import time
from . import accounts, coach_history

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

RPC = 'https://api.devnet.solana.com'
MEMO = 'MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr'
MAX_CLAIMS = 30  # per server process; dedicated devnet-only wallet

class Claim(BaseModel):
    code: str
    token: str


def eligible(g, seat):
    if not g.finished or getattr(g,'rank_void',False):
        return []
    badges = ['Round Complete']
    if seat in g.winners and len(g.winners) < 4:
        badges.append('Royal Victory')
    if g.kind == 'euchre' and (any(h['tricks'][seat]+h['tricks'][(seat+2)%4]==5 for h in g.hand_summaries) if getattr(g,'hand_summaries',[]) else g.tricks[seat]+g.tricks[(seat+2)%4]==5):
        badges.append('Perfect Partnership')
    if g.kind == 'hearts' and g.points[seat] == 0:
        badges.append('Heart of Steel')
    if g.kind == 'cheat' and g.metrics[seat].get('successful_challenges', 0) > 0:
        badges.append('Bluff Buster')
    return badges


async def rpc(client, method, params):
    response = await client.post(RPC, json={'jsonrpc':'2.0','id':1,'method':method,'params':params})
    response.raise_for_status()
    result = response.json()
    if 'error' in result:
        raise RuntimeError('Solana RPC rejected request')
    return result['result']


async def prepare(client, game, badges):
    # Lazy imports keep the existing game playable without Solana installed.
    from solders.keypair import Keypair
    from solders.hash import Hash
    from solders.instruction import Instruction, AccountMeta
    from solders.pubkey import Pubkey
    from solders.transaction import Transaction
    issuer = Keypair.from_json(os.environ['SOLANA_ISSUER_KEYPAIR'])
    award = uuid.uuid4().hex
    memo = json.dumps({'app':'jackofallgames.club','v':1,'award':award,'game':game,'badges':badges}, separators=(',', ':'))
    latest = (await rpc(client, 'getLatestBlockhash', [{'commitment':'confirmed'}]))['value']
    instruction = Instruction(Pubkey.from_string(MEMO), memo.encode(), [AccountMeta(issuer.pubkey(), True, False)])
    tx = Transaction.new_signed_with_payer([instruction], issuer.pubkey(), [issuer], Hash.from_string(latest['blockhash']))
    signature = str(tx.signatures[0])
    receipt = {'award':award,'badges':badges,'game':game,'issuer':str(issuer.pubkey()),'signature':signature,
               'explorer':'https://explorer.solana.com/tx/'+signature+'?cluster=devnet','status':'pending'}
    return receipt, base64.b64encode(bytes(tx)).decode(), latest['lastValidBlockHeight']


async def check(client, receipt, last_valid_height):
    status = (await rpc(client, 'getSignatureStatuses', [[receipt['signature']], {'searchTransactionHistory': True}]))['value'][0]
    if status is not None and status.get('err') is not None:
        receipt['status'] = 'failed'
    elif status is not None and status.get('confirmationStatus') in ('confirmed','finalized'):
        receipt['status'] = status['confirmationStatus']
    elif status is None:
        height = await rpc(client, 'getBlockHeight', [{'commitment':'finalized'}])
        if height > last_valid_height:
            receipt['status'] = 'expired_or_unverified'
    return receipt


def receipt_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS jack_solana_receipts (
        account_id TEXT NOT NULL, match_id TEXT NOT NULL, receipt TEXT NOT NULL,
        last_valid_height BIGINT NOT NULL, created_at DOUBLE PRECISION NOT NULL,
        PRIMARY KEY(account_id,match_id))''')
def stored(owner,key):
    with coach_history.database() as (db,p):
        receipt_schema(db)
        row=db.execute(f'SELECT receipt,last_valid_height FROM jack_solana_receipts WHERE account_id={p} AND match_id={p}',(owner,key)).fetchone()
        return (json.loads(row[0]),row[1]) if row else None
def reserve(owner,key,receipt,height):
    with coach_history.database() as (db,p):
        receipt_schema(db)
        # Durable daily cap for the dedicated Devnet issuer; single game server worker.
        n=db.execute(f'SELECT COUNT(*) FROM jack_solana_receipts WHERE created_at>={p}',(time.time()//86400*86400,)).fetchone()[0]
        if n>=MAX_CLAIMS:raise HTTPException(429,'Devnet daily claim limit reached')
        cur=db.execute('INSERT INTO jack_solana_receipts VALUES ('+','.join([p]*5)+') ON CONFLICT DO NOTHING',(owner,key,json.dumps(receipt),height,time.time()))
        return cur.rowcount==1
def update_receipt(owner,key,receipt):
    if receipt.get('status')=='pending':return
    with coach_history.database() as (db,p):
        receipt_schema(db)
        db.execute(f'UPDATE jack_solana_receipts SET receipt={p} WHERE account_id={p} AND match_id={p}',(json.dumps(receipt),owner,key))

def build_achievement_router(get_room, seat_for):
    router = APIRouter(prefix='/api/achievements')
    # Demo: memory only, shared by a single Uvicorn process. Not a production ledger.
    claims = {}
    budget_lock = asyncio.Lock()
    issued = 0

    def context(req,request):
        room = get_room(req.code)
        seat = seat_for(room, req.token)
        if getattr(room,'tutorial',False) or not room.game or not room.game.finished:
            raise HTTPException(409, 'Finish your round first')
        # The original app uses one game per room. Include start time to distinguish new games.
        player=room.players[seat] if hasattr(room,'players') else None
        owner=getattr(player,'account_id',None)
        if owner:
            a=accounts.current(request)
            if a['id']!=owner:raise HTTPException(403,'Not your receipt')
        elif accounts.require_account():raise HTTPException(401,'Sign in to claim')
        if not eligible(room.game,seat):raise HTTPException(409,'No eligible achievement')
        return room, seat, (room.code, room.game.events[0]['timestamp'], seat),owner

    @router.get('/receipts')
    def receipts(request:Request):
        a=accounts.current(request)
        with coach_history.database() as (db,p):
            receipt_schema(db)
            rows=db.execute(f'SELECT match_id,receipt FROM jack_solana_receipts WHERE account_id={p} ORDER BY created_at DESC LIMIT 100',(a['id'],)).fetchall()
        return {'receipts':[dict(json.loads(r),match_id=k) for k,r in rows]}

    @router.post('/receipts/status')
    async def receipt_status(request:Request,match_id:str):
        accounts.check_origin(request);a=await asyncio.to_thread(accounts.current,request)
        accounts.rate('receipt:'+a['id'],15,60)
        entry=await asyncio.to_thread(stored,a['id'],match_id)
        if not entry:raise HTTPException(404,'Receipt unavailable')
        receipt,height=entry
        if receipt['status']=='pending':
            async with httpx.AsyncClient(timeout=8) as client:
                try:await check(client,receipt,height)
                except Exception:pass
            await asyncio.to_thread(update_receipt,a['id'],match_id,receipt)
        return receipt

    @router.post('/preview')
    async def preview(req: Claim, request:Request):
        room, seat, key, owner = await asyncio.to_thread(context,req,request)
        entry=await asyncio.to_thread(stored,owner,str(key)) if owner else claims.get(key)
        return {'badges':eligible(room.game, seat), 'enabled':bool(os.getenv('SOLANA_ISSUER_KEYPAIR')),
                'receipt':entry[0] if entry else None}

    @router.post('/claim')
    async def claim(req: Claim, request:Request):
        nonlocal issued
        accounts.check_origin(request)
        room, seat, key, owner = await asyncio.to_thread(context,req,request)
        if not os.getenv('SOLANA_ISSUER_KEYPAIR'):
            raise HTTPException(503, 'Solana achievement issuer is not configured')
        async with room.lock:
            async with httpx.AsyncClient(timeout=8) as client:
                entry=await asyncio.to_thread(stored,owner,str(key)) if owner else claims.get(key)
                if entry is None:
                    async with budget_lock:
                        if issued >= MAX_CLAIMS:
                            raise HTTPException(429, 'Devnet demo claim limit reached')
                        # Reserve before preparing to bound concurrent public requests.
                        issued += 1
                    try:
                        receipt, wire, height = await prepare(client, room.game.kind, eligible(room.game, seat))
                    except Exception:
                        # No transaction has been broadcast; return safe generic error.
                        raise HTTPException(502, 'Could not prepare Devnet receipt; check issuer and RPC')
                    # Save signature before broadcast. Never blindly resubmit a new transaction.
                    if owner:
                        async with budget_lock:
                            reserved=await asyncio.to_thread(reserve,owner,str(key),receipt,height)
                        if not reserved:
                            entry=await asyncio.to_thread(stored,owner,str(key))
                            return entry[0]
                    else:claims[key]=(receipt,height)
                    entry=(receipt,height)
                    try:
                        signature = await rpc(client, 'sendTransaction', [wire, {'encoding':'base64','preflightCommitment':'confirmed','maxRetries':2}])
                        if signature != receipt['signature']:
                            raise RuntimeError('Unexpected transaction signature')
                    except Exception:
                        # A timeout can mean the transaction did land. Check the known signature.
                        pass
                receipt, height = entry
                if receipt['status'] == 'pending':
                    try:
                        # Initial check only; browser may ask for status again.
                        await check(client, receipt, height)
                    except Exception:
                        pass
                if owner:await asyncio.to_thread(update_receipt,owner,str(key),receipt)
                return dict(receipt)
    return router
