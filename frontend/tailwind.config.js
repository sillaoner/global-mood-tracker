/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        moodBg: '#0a0a0f'
      },
      fontFamily: {
        headline: ['"Space Mono"', 'monospace'],
        body: ['"DM Sans"', 'sans-serif']
      }
    }
  },
  plugins: []
};
