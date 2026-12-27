import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#FF5C24",
          hover: "#E84B14",
          soft: "#FFF1EC",
          border: "#FFD4C4",
        },
        surface: {
          bg: "var(--bg)",
          card: "var(--card)",
          muted: "var(--muted)",
          border: "var(--border)",
        },
        ink: {
          DEFAULT: "var(--ink)",
          secondary: "var(--ink-secondary)",
          muted: "var(--ink-muted)",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "Roboto", "sans-serif"],
      },
      boxShadow: {
        soft: "0 2px 12px rgba(20, 18, 16, 0.05)",
        card: "0 4px 24px rgba(20, 18, 16, 0.06)",
        float: "0 12px 32px rgba(255, 92, 36, 0.25)",
      },
    },
  },
  plugins: [],
};

export default config;
