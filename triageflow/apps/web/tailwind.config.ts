import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "var(--background)",
        foreground: "var(--foreground)",
        esi: {
          1: "#dc2626", // Red - Resuscitation
          2: "#ea580c", // Orange - Emergent
          3: "#ca8a04", // Yellow/Gold - Urgent
          4: "#16a34a", // Green - Less Urgent
          5: "#2563eb", // Blue - Non-urgent
        },
      },
    },
  },
  plugins: [],
};
export default config;
