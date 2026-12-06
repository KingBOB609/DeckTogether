"""Optional Devnet achievement receipts. Mount before the catch-all static route."""
import asyncio
import base64
import json
import os
import uuid

import httpx
from fastapi import APIRouter, HTTPException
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


def build_achievement_router(get_room, seat_for):
    router = APIRouter(prefix='/api/achievements')
    # Demo: memory only, shared by a single Uvicorn process. Not a production ledger.
    claims = {}
    budget_lock = asyncio.Lock()
    issued = 0

    def context(req):
        room = get_room(req.code)
        seat = seat_for(room, req.token)
        if getattr(room,'tutorial',False) or not room.game or not room.game.finished:
            raise HTTPException(409, 'Finish your round first')
        # The original app uses one game per room. Include start time to distinguish new games.
        return room, seat, (room.code, room.game.events[0]['timestamp'], seat)

    @router.post('/preview')
    async def preview(req: Claim):
        room, seat, key = context(req)
        return {'badges':eligible(room.game, seat), 'enabled':bool(os.getenv('SOLANA_ISSUER_KEYPAIR')),
                'receipt':claims[key][0] if key in claims else None}

    @router.post('/claim')
    async def claim(req: Claim):
        nonlocal issued
        room, seat, key = context(req)
        if not os.getenv('SOLANA_ISSUER_KEYPAIR'):
            raise HTTPException(503, 'Solana achievement issuer is not configured')
        async with room.lock:
            async with httpx.AsyncClient(timeout=8) as client:
                if key not in claims:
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
                    claims[key] = (receipt, height)
                    try:
                        signature = await rpc(client, 'sendTransaction', [wire, {'encoding':'base64','preflightCommitment':'confirmed','maxRetries':2}])
                        if signature != receipt['signature']:
                            raise RuntimeError('Unexpected transaction signature')
                    except Exception:
                        # A timeout can mean the transaction did land. Check the known signature.
                        pass
                receipt, height = claims[key]
                if receipt['status'] == 'pending':
                    try:
                        # Initial check only; browser may ask for status again.
                        await check(client, receipt, height)
                    except Exception:
                        pass
                return dict(receipt)
    return router
