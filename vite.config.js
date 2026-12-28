import config from './config.js';
import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
export default {
  plugins: [tailwindcss(), sveltekit(config.kit)],
  server: { fs: { deny: ['**/private/**', '**/fixtures/**', '**/sandbox/**', '**/.env*', '**/immich-3.4.3/**'] } },
};
