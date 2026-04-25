import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#11212d",
        mist: "#dbe4eb",
        ember: "#f97316",
        leaf: "#0f766e",
        canvas: "#f7f4ed"
      },
      fontFamily: {
        display: ["Georgia", "serif"],
        body: ["Segoe UI", "sans-serif"]
      }
    }
  },
  plugins: []
} satisfies Config;
