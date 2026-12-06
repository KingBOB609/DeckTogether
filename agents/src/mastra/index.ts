import './environment.js';
import { gameBuilderAgent } from './agents/game-builder-agent.js';

import { Mastra } from '@mastra/core/mastra';
import {
  feedbackReviewerAgent,
  gameplayAnalystAgent,
  jackAssistantAgent,
  learningCoachAgent,
  pbmCoachAgent,
} from './agents/coach-agent.js';
import { postGameWorkflow } from './workflows/post-game-workflow.js';

export const mastra = new Mastra({
  server: { host: process.env.HOST || '127.0.0.1', port: Number(process.env.PORT || 4111) },
  agents: {
    gameplayAnalystAgent,
    pbmCoachAgent,
    learningCoachAgent,
    feedbackReviewerAgent,
    jackAssistantAgent,
    gameBuilderAgent,
  },
  workflows: { postGameWorkflow },
});