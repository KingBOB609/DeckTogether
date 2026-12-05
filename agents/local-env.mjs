import dotenv from 'dotenv';
import { fileURLToPath } from 'node:url';

// Load the development configuration before the CLI bundles and starts its worker.
for (const file of ['../.env', '.env']) {
  dotenv.config({ path: fileURLToPath(new URL(file, import.meta.url)), quiet: true });
}
process.env.GOOGLE_API_KEY ||= process.env.GOOGLE_GENERATIVE_AI_API_KEY || process.env.GEMINI_API_KEY || '';
process.env.HOST = '127.0.0.1';
process.env.PORT ||= '4111';
