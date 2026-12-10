import type { Config } from "tailwindcss";

/**
 * MilkShield "field journal" palette. The standard Tailwind names are re-mapped to
 * earthy tones so every existing component picks up the new look:
 *   emerald → forest green (primary)   amber → ochre (caution)
 *   red     → clay (danger)            slate → warm stone (neutrals)
 */
const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        paper: { DEFAULT: "#F4EFE4", deep: "#EAE2D1" },
        ink: { DEFAULT: "#1C1B17", soft: "#4B473E" },
        maize: { DEFAULT: "#D89B2B", deep: "#A86F13" },
        emerald: {
          50: "#F1F4EF",
          100: "#DFE8DC",
          200: "#C2D3BE",
          300: "#9CB897",
          400: "#6F9670",
          500: "#4C7A52",
          600: "#3A6342",
          700: "#2E5136",
          800: "#23412C",
          900: "#1B3323",
          950: "#102117",
        },
        amber: {
          50: "#FBF5E8",
          100: "#F5E6C4",
          200: "#ECD08E",
          300: "#E2B75A",
          400: "#D89F35",
          500: "#C98A1B",
          600: "#A86F13",
          700: "#855512",
          800: "#6B4414",
          900: "#573814",
          950: "#321E08",
        },
        red: {
          50: "#FBF1EE",
          100: "#F5DCD4",
          200: "#EBB8A9",
          300: "#DD8E78",
          400: "#CC6A50",
          500: "#B4452A",
          600: "#9A3822",
          700: "#7E2E1E",
          800: "#66271C",
          900: "#54231B",
          950: "#2E0F0B",
        },
        slate: {
          50: "#F8F5EF",
          100: "#EFEAE0",
          200: "#E2DACB",
          300: "#CEC3AF",
          400: "#A69C88",
          500: "#7C7363",
          600: "#5E574B",
          700: "#48433A",
          800: "#302D27",
          900: "#1F1D19",
          950: "#12110E",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        display: ["var(--font-display)", "Georgia", "serif"],
        bengali: ["var(--font-bengali)", "Hind Siliguri", "Noto Sans Bengali", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
