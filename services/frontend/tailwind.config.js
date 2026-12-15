/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: "#f3efe6",
        ink: "#1b2421",
        tide: "#0f5c56",
        clay: "#a14a32",
        card: "#fffdf8",
        line: "#e3d8c6",
      },
      fontFamily: {
        serif: ["Fraunces", "Palatino Linotype", "Palatino", "serif"],
        sans: ["Source Sans 3", "Segoe UI", "sans-serif"],
      },
    },
  },
  plugins: [],
};
