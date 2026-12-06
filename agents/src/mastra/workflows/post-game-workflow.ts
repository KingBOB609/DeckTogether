import { createWorkflow, createStep } from '@mastra/core/workflows';
import { z } from 'zod';
import {
  fetchAccountGoals,
  saveAccountGoal,
} from '../tools/coaching-tools.js';

function parseJsonObject<T>(raw: string): T {
  const cleaned = raw.replace(/```json|```/g, '').trim();
  const match = cleaned.match(/\{[\s\S]*\}/);
  return JSON.parse(match ? match[0] : cleaned) as T;
}

const GameEventSchema = z.object({
  seq: z.number(),
  text: z.string(),
  kind: z.string(),
  timestamp: z.number().optional(),
  hand: z.number().optional(),
  seat: z.number().optional(),
  card: z.string().optional(),
  bid: z.number().optional(),
  suit: z.string().optional(),
  rank: z.string().optional(),
  target: z.number().optional(),
  success: z.boolean().optional(),
});

const MetricsSchema = z.object({
  plays: z.number(),
  partner_already_winning: z.number(),
  overtakes_partner: z.number(),
  challenges: z.number(),
  successful_challenges: z.number(),
  truthful_plays: z.number(),
  bluffs: z.number(),
});

const WorkflowInputSchema = z.object({
  roomCode: z.string(),
  gameKind: z.enum(['spades', 'hearts', 'euchre', 'cheat']),
  seat: z.number().int().min(0).max(3),
  playerName: z.string(),
  metrics: MetricsSchema,
  points: z.array(z.number()),
  tricks: z.array(z.number()),
  winners: z.array(z.number()),
  baseline: z.string(),
  matchFormat: z.enum(["quick","full"]).optional(),
  matchSummary: z.record(z.string(),z.unknown()).optional(),
  fallbackEvents: z.array(GameEventSchema).optional(),
  accountKey: z.string().regex(/^[a-f0-9]{64}$/).optional(),
  authenticatedHistory: z.object({
    status: z.string(), same_game_rounds: z.number(), same_game_wins: z.number(),
    recent_rounds: z.array(z.object({won:z.boolean(), points:z.number(), tricks:z.number(), metrics:MetricsSchema.partial(), date:z.string().optional(), schema_version:z.number().optional(), format:z.string().optional(), hands_completed:z.number().nullable().optional(), total_tricks:z.number().nullable().optional(), outcome:z.string().optional()})),
    source: z.enum(['tiger_data','sqlite']).optional(),
  }).optional(),
});

const KeyDecisionSchema = z.object({
  seq: z.number(),
  kind: z.string(),
  summary: z.string(),
  whyImportant: z.string(),
});

const HistoryComparisonSchema = z.object({
  priorGamesCount: z.number(),
  previousGame: z
    .object({
      room: z.string(),
      won: z.boolean(),
      tricks: z.number(),
      points: z.number(),
      overtakesPartner: z.number(),
      partnerAlreadyWinning: z.number(),
      challenges: z.number(),
      successfulChallenges: z.number(),
    })
    .nullable(),
  currentGame: z.object({
    won: z.boolean(),
    tricks: z.number(),
    points: z.number(),
    overtakesPartner: z.number(),
    partnerAlreadyWinning: z.number(),
    challenges: z.number(),
    successfulChallenges: z.number(),
  }),
});

const Step1OutputSchema = WorkflowInputSchema.extend({
  events: z.array(GameEventSchema),
  historySource: z.enum(['tiger_data', 'fallback']),
  keyDecisions: z.array(KeyDecisionSchema),
  historyComparison: HistoryComparisonSchema,
  priorGoals: z.array(
    z.object({
      game: z.string(),
      goal: z.string(),
      pbmPrinciple: z.string(),
    })
  ),
});

const Step2OutputSchema = Step1OutputSchema.extend({
  gameplaySummary: z.string(),
  trendVsPrevious: z.string(),
  successfulStrategies: z.array(z.string()),
  mistakesOrRisks: z.array(z.string()),
  usedGemini: z.boolean(),
});

const Step3OutputSchema = Step2OutputSchema.extend({
  pbmPrinciples: z.array(z.string()),
  pbmConnection: z.string(),
});

const Step4OutputSchema = Step3OutputSchema.extend({
  learningGoal: z.string(),
  nextRoundExperiment: z.string(),
});

const Step5OutputSchema = z.object({
  text: z.string(),
  spokenScript: z.string(),
  pbmPrinciples: z.array(z.string()),
  keyDecisions: z.array(KeyDecisionSchema),
  learningGoal: z.string(),
  historyComparison: HistoryComparisonSchema,
  verified: z.boolean(),
  reviewNotes: z.string(),
  goalSaved: z.boolean(),
  historySource: z.enum(['tiger_data', 'fallback']),
  usedGemini: z.boolean(),
});

const FinalOutputSchema = Step5OutputSchema.extend({
  audioBase64: z.string().nullable(),
  audioGenerated: z.boolean(),
});

// STEP 1: Retrieve current game log + player history & prior goals from Tiger Data
const retrieveHistoryStep = createStep({
  id: 'retrieve-player-history',
  inputSchema: WorkflowInputSchema,
  outputSchema: Step1OutputSchema,
  execute: async ({ inputData }) => {
    // Python is authoritative for authenticated completed-round history. Never query by player name.
    const events = inputData.fallbackEvents ?? [];
    const history = inputData.authenticatedHistory;
    const historySource: 'tiger_data' | 'fallback' = history?.status === 'available' && history.source === 'tiger_data' ? 'tiger_data' : 'fallback';
    const prev = history?.status === 'available' ? (inputData.matchFormat ? history.recent_rounds.find(r=>r.schema_version===2 && r.format===inputData.matchFormat) : history.recent_rounds[0]) ?? null : null;
    const priorGoals = await fetchAccountGoals(inputData.accountKey, inputData.gameKind, inputData.roomCode);
    const won = inputData.winners.includes(inputData.seat);
    const historyComparison: z.infer<typeof HistoryComparisonSchema> = {
      priorGamesCount: history?.status === 'available' ? history.same_game_rounds : 0,
      previousGame: prev
        ? {
            room: prev.date ?? 'Previous round',
            won: prev.won,
            tricks: prev.tricks,
            points: prev.points,
            overtakesPartner: prev.metrics?.overtakes_partner ?? 0,
            partnerAlreadyWinning: prev.metrics?.partner_already_winning ?? 0,
            challenges: prev.metrics?.challenges ?? 0,
            successfulChallenges: prev.metrics?.successful_challenges ?? 0,
          }
        : null,
      currentGame: {
        won,
        tricks: inputData.tricks[inputData.seat] ?? 0,
        points: inputData.points[inputData.seat] ?? 0,
        overtakesPartner: inputData.metrics.overtakes_partner,
        partnerAlreadyWinning: inputData.metrics.partner_already_winning,
        challenges: inputData.metrics.challenges,
        successfulChallenges: inputData.metrics.successful_challenges,
      },
    };

    // Deterministic extraction of pivotal moments to ground the AI agents
    const { seat, gameKind, metrics } = inputData;
    const keyDecisions: z.infer<typeof KeyDecisionSchema>[] = [];

    for (const e of events) {
      if (e.kind === 'bid' && e.seat === seat) {
        keyDecisions.push({
          seq: e.seq,
          kind: e.kind,
          summary: e.text,
          whyImportant: 'Opening bid sets shared team expectations and risk appetite.',
        });
      } else if (e.kind === 'trump' && e.seat === seat) {
        keyDecisions.push({
          seq: e.seq,
          kind: e.kind,
          summary: e.text,
          whyImportant: 'Calling trump commits the partnership to winning at least 3 of 5 tricks.',
        });
      } else if (e.kind === 'challenge' && (e.seat === seat || e.target === seat)) {
        keyDecisions.push({
          seq: e.seq,
          kind: e.kind,
          summary: e.text,
          whyImportant:
            e.seat === seat
              ? e.success
                ? 'Successful evidence-based challenge caught a bluff.'
                : 'Unsuccessful challenge absorbed the pile.'
              : 'Opponent challenged your claim.',
        });
      } else if (
        gameKind === 'hearts' &&
        e.kind === 'play' &&
        e.seat === seat &&
        (e.card === 'QS' || e.card?.endsWith('H'))
      ) {
        keyDecisions.push({
          seq: e.seq,
          kind: e.kind,
          summary: e.text,
          whyImportant: 'Played a penalty card (Queen of Spades or Heart).',
        });
      } else if (
        (gameKind === 'spades' || gameKind === 'euchre') &&
        e.kind === 'trick' &&
        (e.seat === seat || e.seat === (seat + 2) % 4)
      ) {
        keyDecisions.push({
          seq: e.seq,
          kind: e.kind,
          summary: e.text,
          whyImportant:
            e.seat === seat
              ? 'You won the trick and took lead control.'
              : 'Your partner won the trick, advancing team alignment.',
        });
      }
    }

    if (
      (gameKind === 'spades' || gameKind === 'euchre') &&
      metrics.partner_already_winning > 0
    ) {
      keyDecisions.unshift({
        seq: 0,
        kind: 'teamwork_metric',
        summary: `Partner already winning on ${metrics.partner_already_winning} turns; you overtook them ${metrics.overtakes_partner} times.`,
        whyImportant: 'Measures card conservation and Comparative Advantage.',
      });
    }

    const selectedDecisions =
      keyDecisions.length > 6
        ? [
            keyDecisions[0],
            keyDecisions[1],
            keyDecisions[Math.floor(keyDecisions.length / 2)],
            ...keyDecisions.slice(-3),
          ]
        : keyDecisions;

    return {
      ...inputData,
      events,
      historySource,
      keyDecisions: selectedDecisions,
      historyComparison,
      priorGoals,
    };
  },
});

// STEP 2: Gameplay Analyst evaluates moves, mistakes, strategies, and trends
const analyzeGameplayStep = createStep({
  id: 'analyze-gameplay',
  inputSchema: Step1OutputSchema,
  outputSchema: Step2OutputSchema,
  execute: async ({ inputData, mastra }) => {
    const analyst = mastra.getAgent('gameplayAnalystAgent');
    const payload = JSON.stringify(
      {
        game: inputData.gameKind,
        playerName: inputData.playerName,
        seatNumber: inputData.seat + 1,
        points: inputData.points,
        tricks: inputData.tricks,
        winners: inputData.winners,
        metrics: inputData.metrics,
        historyComparison: inputData.historyComparison,
        authenticatedHistory: inputData.authenticatedHistory,
        keyDecisions: inputData.keyDecisions,
        matchSummary: inputData.matchSummary,
        matchFormat: inputData.matchFormat,
        recentEvents: inputData.events,
      },
      null,
      2
    );

    try {
      const res = await analyst.generate(
        `Analyze this completed round and compare it with prior game history:\n${payload}`
      );
      const parsed = parseJsonObject<{
        gameplaySummary?: string;
        trendVsPrevious?: string;
        successfulStrategies?: string[];
        mistakesOrRisks?: string[];
      }>(res.text);

      return {
        ...inputData,
        gameplaySummary: parsed.gameplaySummary || inputData.baseline,
        trendVsPrevious:
          parsed.trendVsPrevious ||
          (inputData.historyComparison.previousGame
            ? 'Compared this round against your prior recorded game.'
            : (inputData.authenticatedHistory?.status === 'available' ? 'No comparable recorded match of the same format was found.' : 'Prior-round history is unavailable.')),
        successfulStrategies: Array.isArray(parsed.successfulStrategies)
          ? parsed.successfulStrategies
          : [],
        mistakesOrRisks: Array.isArray(parsed.mistakesOrRisks) ? parsed.mistakesOrRisks : [],
        usedGemini: true,
      };
    } catch (err) {
      console.warn('Gameplay Analyst fallback:', err);
      return {
        ...inputData,
        gameplaySummary: inputData.baseline,
        trendVsPrevious: '',
        successfulStrategies: [],
        mistakesOrRisks: [],
        usedGemini: false,
      };
    }
  },
});

// STEP 3: PBM Coach maps concrete decisions to Koch's PBM principles
const pbmCoachingStep = createStep({
  id: 'identify-pbm-connection',
  inputSchema: Step2OutputSchema,
  outputSchema: Step3OutputSchema,
  execute: async ({ inputData, mastra }) => {
    if (!inputData.usedGemini) {
      return {
        ...inputData,
        pbmPrinciples: ['Comparative Advantage', 'Knowledge Processes'],
        pbmConnection:
          'Comparative Advantage and Knowledge Processes: look for moments where conserving strong cards or tracking played suits gives your team an edge.',
      };
    }

    const pbmCoach = mastra.getAgent('pbmCoachAgent');
    const payload = JSON.stringify(
      {
        game: inputData.gameKind,
        gameplaySummary: inputData.gameplaySummary,
        trendVsPrevious: inputData.trendVsPrevious,
        successfulStrategies: inputData.successfulStrategies,
        mistakesOrRisks: inputData.mistakesOrRisks,
        keyDecisions: inputData.keyDecisions,
        metrics: inputData.metrics,
      },
      null,
      2
    );

    try {
      const res = await pbmCoach.generate(
        `Connect these analyzed gameplay decisions to Koch's PBM principles:\n${payload}`
      );
      const parsed = parseJsonObject<{
        pbmPrinciples?: string[];
        pbmConnection?: string;
      }>(res.text);

      return {
        ...inputData,
        pbmPrinciples:
          Array.isArray(parsed.pbmPrinciples) && parsed.pbmPrinciples.length > 0
            ? parsed.pbmPrinciples
            : ['Comparative Advantage'],
        pbmConnection:
          parsed.pbmConnection ||
          'Use each hand to practice aligning with your partner and updating decisions as new card evidence appears.',
      };
    } catch (err) {
      console.warn('PBM Coach fallback:', err);
      return {
        ...inputData,
        pbmPrinciples: ['Comparative Advantage', 'Knowledge Processes'],
        pbmConnection:
          'Focus on Comparative Advantage and Knowledge Processes by tracking played cards and supporting your partner’s strongest turns.',
      };
    }
  },
});

// STEP 4: Personal Learning Coach reviews prior goals & creates a tailored next-game challenge
const learningCoachStep = createStep({
  id: 'generate-learning-goal',
  inputSchema: Step3OutputSchema,
  outputSchema: Step4OutputSchema,
  execute: async ({ inputData, mastra }) => {
    if (!inputData.usedGemini) {
      return {
        ...inputData,
        learningGoal: 'Track played high cards and test one intentional adjustment next round.',
        nextRoundExperiment:
          'In your next round, pick one specific tactic—such as tracking trump or conserving high cards when your partner is winning—and evaluate the result.',
      };
    }

    const learningCoach = mastra.getAgent('learningCoachAgent');
    const payload = JSON.stringify(
      {
        playerName: inputData.playerName,
        game: inputData.gameKind,
        historyComparison: inputData.historyComparison,
        authenticatedHistory: inputData.authenticatedHistory,
        priorGoals: inputData.priorGoals,
        gameplaySummary: inputData.gameplaySummary,
        mistakesOrRisks: inputData.mistakesOrRisks,
        pbmPrinciples: inputData.pbmPrinciples,
      },
      null,
      2
    );

    try {
      const res = await learningCoach.generate(
        `Create a personalized learning goal and next-round experiment for this player:\n${payload}`
      );
      const parsed = parseJsonObject<{
        learningGoal?: string;
        nextRoundExperiment?: string;
      }>(res.text);

      return {
        ...inputData,
        learningGoal:
          parsed.learningGoal || 'Practice disciplined card conservation and bid accuracy next round.',
        nextRoundExperiment:
          parsed.nextRoundExperiment ||
          'Next game, focus on one concrete habit and check how it affects your trick total.',
      };
    } catch (err) {
      console.warn('Learning Coach fallback:', err);
      return {
        ...inputData,
        learningGoal: 'Test one focused adjustment in your next game.',
        nextRoundExperiment:
          'Choose one tactic from this round’s feedback, apply it deliberately next game, and compare the outcome.',
      };
    }
  },
});

// STEP 5: Feedback Reviewer fact-checks against raw events AND saves session + goal to Tiger Data
const verifyAndSaveStep = createStep({
  id: 'verify-and-save-feedback',
  inputSchema: Step4OutputSchema,
  outputSchema: Step5OutputSchema,
  execute: async ({ inputData, mastra }) => {
    let observation = [inputData.gameplaySummary, inputData.trendVsPrevious]
      .filter(Boolean)
      .join(' ');
    let pbmConnection = inputData.pbmConnection;
    let nextRoundExperiment = inputData.nextRoundExperiment;
    let learningGoal = inputData.learningGoal;
    let verified = false;
    let reviewNotes = 'Skipped AI verification (fallback mode).';
    let spokenScript = `${observation} ${nextRoundExperiment}`.slice(0, 1400);

    if (inputData.usedGemini) {
      const reviewer = mastra.getAgent('feedbackReviewerAgent');
      const payload = JSON.stringify(
        {
          playerName: inputData.playerName,
          game: inputData.gameKind,
          seatNumber: inputData.seat + 1,
          rawMetrics: inputData.metrics,
          rawPoints: inputData.points,
          rawTricks: inputData.tricks,
          rawWinners: inputData.winners,
          historyComparison: inputData.historyComparison,
        authenticatedHistory: inputData.authenticatedHistory,
          matchSummary: inputData.matchSummary,
          matchFormat: inputData.matchFormat,
          rawEvents: inputData.events,
          draftCoaching: {
            gameplaySummary: inputData.gameplaySummary,
            trendVsPrevious: inputData.trendVsPrevious,
            pbmPrinciples: inputData.pbmPrinciples,
            pbmConnection: inputData.pbmConnection,
            learningGoal: inputData.learningGoal,
            nextRoundExperiment: inputData.nextRoundExperiment,
          },
        },
        null,
        2
      );

      try {
        const res = await reviewer.generate(
          `Fact-check this coaching draft against raw gameplay evidence and produce the final verified report + Jack's spoken script:\n${payload}`
        );
        const parsed = parseJsonObject<{
          verified?: boolean;
          reviewNotes?: string;
          observation?: string;
          pbmConnection?: string;
          nextRoundExperiment?: string;
          learningGoal?: string;
          spokenScript?: string;
        }>(res.text);

        observation = parsed.observation || observation;
        pbmConnection = parsed.pbmConnection || pbmConnection;
        nextRoundExperiment = parsed.nextRoundExperiment || nextRoundExperiment;
        learningGoal = parsed.learningGoal || learningGoal;
        verified = parsed.verified === true;
        reviewNotes = parsed.reviewNotes || 'Verified against recorded round events.';
        spokenScript = (parsed.spokenScript || `${observation} ${nextRoundExperiment}`).slice(0, 1400);
      } catch (err) {
        console.warn('Feedback Reviewer fallback:', err);
        reviewNotes = 'Reviewer agent timed out; used unverified draft.';
      }
    }

    const text = [observation, pbmConnection, nextRoundExperiment]
      .filter(Boolean)
      .join('\n\n')
      .slice(0, 3500);

    const goalSaved = await saveAccountGoal(inputData.accountKey, inputData.gameKind, inputData.roomCode, learningGoal, inputData.pbmPrinciples[0] ?? 'Continuous Improvement');

    return {
      text: text || inputData.baseline,
      spokenScript,
      pbmPrinciples: inputData.pbmPrinciples,
      keyDecisions: inputData.keyDecisions,
      learningGoal,
      historyComparison: inputData.historyComparison,
      verified,
      reviewNotes,
      goalSaved,
      historySource: inputData.historySource,
      usedGemini: inputData.usedGemini,
    };
  },
});

// STEP 6: ElevenLabs narrates Jack's verified report
const generateVoiceStep = createStep({
  id: 'generate-elevenlabs-audio',
  inputSchema: Step5OutputSchema,
  outputSchema: FinalOutputSchema,
  execute: async ({ inputData }) => {
    const apiKey = process.env.ELEVENLABS_API_KEY;
    const voiceId = process.env.ELEVENLABS_VOICE_ID;
    const modelId = process.env.ELEVENLABS_MODEL || 'eleven_multilingual_v2';

    if (!apiKey || !voiceId) {
      return { ...inputData, audioBase64: null, audioGenerated: false };
    }

    try {
      const res = await fetch(
        `https://api.elevenlabs.io/v1/text-to-speech/${voiceId}`,
        {
          method: 'POST',
          headers: {
            'xi-api-key': apiKey,
            'Content-Type': 'application/json',
            Accept: 'audio/mpeg',
          },
          body: JSON.stringify({
            text: inputData.spokenScript,
            model_id: modelId,
          }),
        }
      );

      if (!res.ok) {
        console.warn('ElevenLabs failed:', res.status, await res.text());
        return { ...inputData, audioBase64: null, audioGenerated: false };
      }

      const buf = Buffer.from(await res.arrayBuffer());
      return {
        ...inputData,
        audioBase64: buf.toString('base64'),
        audioGenerated: true,
      };
    } catch (err) {
      console.warn('ElevenLabs request error:', err);
      return { ...inputData, audioBase64: null, audioGenerated: false };
    }
  },
});

export const postGameWorkflow = createWorkflow({
  id: 'postGameWorkflow',
  inputSchema: WorkflowInputSchema,
  outputSchema: FinalOutputSchema,
})
  .then(retrieveHistoryStep)
  .then(analyzeGameplayStep)
  .then(pbmCoachingStep)
  .then(learningCoachStep)
  .then(verifyAndSaveStep)
  .then(generateVoiceStep)
  .commit();