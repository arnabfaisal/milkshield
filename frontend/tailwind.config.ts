import type { Config } from "tailwindcss";

/**
 * MilkShield palette, taken from Bangladeshi fields: paddy green, mustard yellow,
 * terracotta clay, warm stone. (Earlier "field journal" tones were more muted.) The standard Tailwind names are re-mapped to
 * earthy tones so every existing component picks up the new look:
 *   emerald → forest green (primary)   amber → ochre (caution)
 *   red     → clay (danger)            slate → warm stone (neutrals)
 * emerald and amber read CSS variables (app/globals.css) so a page can swap them:
 * `.ms-theme-kantha` turns them indigo/terracotta, `.ms-theme-default` restores them.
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
        paper: { DEFAULT: "#FAF6EC", deep: "#F1E9D6" },
        ink: { DEFAULT: "#1C1B17", soft: "#4B473E" },
        maize: { DEFAULT: "#F3B31B", deep: "#B97B06" },
        emerald: {
          50: "rgb(var(--ms-emerald-50) / <alpha-value>)",
          100: "rgb(var(--ms-emerald-100) / <alpha-value>)",
          200: "rgb(var(--ms-emerald-200) / <alpha-value>)",
          300: "rgb(var(--ms-emerald-300) / <alpha-value>)",
          400: "rgb(var(--ms-emerald-400) / <alpha-value>)",
          500: "rgb(var(--ms-emerald-500) / <alpha-value>)",
          600: "rgb(var(--ms-emerald-600) / <alpha-value>)",
          700: "rgb(var(--ms-emerald-700) / <alpha-value>)",
          800: "rgb(var(--ms-emerald-800) / <alpha-value>)",
          900: "rgb(var(--ms-emerald-900) / <alpha-value>)",
          950: "rgb(var(--ms-emerald-950) / <alpha-value>)",
        },
        amber: {
          50: "rgb(var(--ms-amber-50) / <alpha-value>)",
          100: "rgb(var(--ms-amber-100) / <alpha-value>)",
          200: "rgb(var(--ms-amber-200) / <alpha-value>)",
          300: "rgb(var(--ms-amber-300) / <alpha-value>)",
          400: "rgb(var(--ms-amber-400) / <alpha-value>)",
          500: "rgb(var(--ms-amber-500) / <alpha-value>)",
          600: "rgb(var(--ms-amber-600) / <alpha-value>)",
          700: "rgb(var(--ms-amber-700) / <alpha-value>)",
          800: "rgb(var(--ms-amber-800) / <alpha-value>)",
          900: "rgb(var(--ms-amber-900) / <alpha-value>)",
          950: "rgb(var(--ms-amber-950) / <alpha-value>)",
        },
        red: {
          50: "#FDF0EB",
          100: "#FADACF",
          200: "#F4B4A0",
          300: "#EB896C",
          400: "#DF6443",
          500: "#C9472B",
          600: "#A93820",
          700: "#882D1C",
          800: "#6E261B",
          900: "#5A2219",
          950: "#310E09",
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
