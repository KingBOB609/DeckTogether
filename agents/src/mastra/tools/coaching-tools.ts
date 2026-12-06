import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import pg from 'pg';
let pool: pg.Pool | undefined;
function getPool() {
  if (!process.env.DATABASE_URL) return undefined;
  return pool ??= new pg.Pool({ connectionString: process.env.DATABASE_URL, connectionTimeoutMillis: 4000, statement_timeout: 5000, max: 4 });
}
async function goalTable() {
  const db = getPool();
  if (!db) return undefined;
  await db.query(`CREATE TABLE IF NOT EXISTS jack_mastra_goals (profile_hash TEXT NOT NULL, game TEXT NOT NULL, room TEXT NOT NULL, goal TEXT NOT NULL, pbm_principle TEXT NOT NULL, created_at DOUBLE PRECISION NOT NULL, PRIMARY KEY(profile_hash, game, room))`);
  return db;
}
export async function fetchAccountGoals(key: string | undefined, game: string, room: string) {
  if (!key || !/^[a-f0-9]{64}$/.test(key)) return [];
  try {
    const db = await goalTable();
    if (!db) return [];
    const result = await db.query('SELECT game, goal, pbm_principle FROM jack_mastra_goals WHERE profile_hash=$1 AND game=$2 AND room<>$3 ORDER BY created_at DESC LIMIT 3', [key,game,room]);
    return result.rows.map(r => ({game: String(r.game), goal: String(r.goal), pbmPrinciple: String(r.pbm_principle)}));
  } catch { console.warn('Mastra account goal retrieval failed'); return []; }
}
export async function saveAccountGoal(key: string | undefined, game: string, room: string, goal: string, principle: string) {
  if (!key || !/^[a-f0-9]{64}$/.test(key) || !goal.trim()) return false;
  try {
    const db = await goalTable();
    if (!db) return false;
    await db.query('INSERT INTO jack_mastra_goals VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT DO NOTHING', [key,game,room,goal.slice(0,500),principle.slice(0,120),Date.now()/1000]);
    return true;
  } catch { console.warn('Mastra account goal save failed'); return false; }
}

const GAME_RULES: Record<string, { overview: string; coreRules: string[]; starterTips: string[] }> = {
  spades: {
    overview: 'A 4-player partnership trick-taking game where Spades are always trump.',
    coreRules: [
      'Partners sit across from each other and bid how many tricks they expect to win.',
      'You must follow the led suit if able; otherwise you may play a Spade (trump) or discard.',
      'Spades cannot be led until broken (played off-suit) unless you only hold Spades.',
      'Making your team bid scores 10 per bid trick plus 1 per overtrick; missing loses 10 per bid trick. Nil scores +100/−100; ten bags cost 100 points; failed nil tricks count as bags only. Full match to 500, quick match one hand.',
    ],
    starterTips: [
      'Avoid overtaking your partner when they are already winning the trick—save high cards for later.',
      'Bid conservatively with weak off-suit Aces and count high Spades carefully.',
    ],
  },
  euchre: {
    overview: 'A fast 5-trick partnership game played with a 24-card deck (9 through Ace).',
    coreRules: [
      'The Jack of the trump suit is the highest card (Right Bower); the Jack of the same-color suit is second highest (Left Bower).',
      'Order up the exposed card or pass; dealer picks up and discards if ordered. Second round calls another suit or passes; all pass redeals. Caller may go alone; sweep alone scores four. The calling team needs 3 of 5 tricks.',
      'A full match is to 10 points; quick match is one hand.',
      'Follow suit when able; trump beats non-trump.',
    ],
    starterTips: [
      'Call trump when you hold at least two strong trumps and an off-suit Ace.',
      'Lead trump early when your team called it to pull out opponents’ bowers.',
    ],
  },
  hearts: {
    overview: 'A 4-player trick-avoidance game where the lowest score wins.',
    coreRules: [
      'Each Heart taken in a trick counts as 1 penalty point; the Queen of Spades counts as 13.',
      'Pass three cards left, right, across, then hold. Two of clubs opens each hand. Follow suit; hearts cannot be led before broken unless only hearts remain. Full match to 100 penalty points, lowest total wins; quick match one hand.',
      'Taking all 26 penalty points (Shooting the Moon) flips the penalty to opponents.',
    ],
    starterTips: [
      'Track whether the Queen of Spades and Ace/King of Spades have been played.',
      'Void a short suit early so you can safely dump Hearts or the Queen of Spades.',
    ],
  },
  cheat: {
    overview: 'Also called BS—a fast game of probability, reading patterns, and calculated challenges.',
    coreRules: [
      'Players take turns placing cards face down while declaring the required sequential rank.',
      'Only the next player may challenge (Call BS), or play exactly one card for the next rank. An empty hand wins only if the final claim survives.',
      'If the claim was a bluff, the player who played picks up the pile; if truthful, the challenger picks up the pile.',
    ],
    starterTips: [
      'Track cards you hold in your own hand to spot mathematically impossible claims.',
      'In BS, bluffing is a core game mechanic—evaluate claims using evidence rather than guesses.',
    ],
  },
};

const PBM_PRINCIPLES = [
  {
    name: 'Vision & Alignment',
    summary: 'Setting a shared direction so teammates coordinate around a common objective.',
    cardGameApplication: 'Bidding accurately in Spades or calling trump in Euchre so your partner knows whether to play aggressively or protect tricks.',
  },
  {
    name: 'Comparative Advantage',
    summary: 'Allocating effort and resources to whoever is best positioned to create value.',
    cardGameApplication: 'Letting your partner’s winning card hold a trick so you conserve trumps and Aces for moments only you can win.',
  },
  {
    name: 'Knowledge Processes',
    summary: 'Actively gathering evidence, updating mental models, and testing assumptions against reality.',
    cardGameApplication: 'Tracking played cards, noticing opponent discards, and using probability before challenging a claim in BS or ducking a trick in Hearts.',
  },
  {
    name: 'Decision Rights & Accountability',
    summary: 'Making clear, ownership-backed decisions with disciplined risk assessment.',
    cardGameApplication: 'Deciding when to lead trump, take over a trick, or challenge a bluff based on expected reward versus downside.',
  },
  {
    name: 'Humility & Continuous Improvement',
    summary: 'Treating every outcome as feedback for the next experiment rather than personal judgment.',
    cardGameApplication: 'Reviewing one key turn after a round and picking a single concrete tactic to test in the next game.',
  },
];

export const getGameRulesTool = createTool({
  id: 'get-game-rules',
  description:
    'Look up official rules, objectives, and beginner coaching tips for Spades, Euchre, Hearts, or BS/Cheat.',
  inputSchema: z.object({
    gameKind: z.enum(['spades', 'hearts', 'euchre', 'cheat']),
  }),
  execute: async ({ gameKind }) => {
    return { gameKind, ...GAME_RULES[gameKind] };
  },
});

export const getPbmPrinciplesTool = createTool({
  id: 'get-pbm-principles',
  description:
    'Retrieve Koch Principle-Based Management (PBM) concepts and how each principle applies to card-game strategy and teamwork.',
  inputSchema: z.object({
    topic: z
      .string()
      .optional()
      .describe('Optional principle name or keyword such as comparative advantage, vision, knowledge, or humility'),
  }),
  execute: async ({ topic }) => {
    if (!topic) return { principles: PBM_PRINCIPLES };
    const q = topic.toLowerCase();
    const matches = PBM_PRINCIPLES.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.summary.toLowerCase().includes(q) ||
        p.cardGameApplication.toLowerCase().includes(q)
    );
    return { principles: matches.length > 0 ? matches : PBM_PRINCIPLES };
  },
});