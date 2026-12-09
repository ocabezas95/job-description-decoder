/** @type {import('tailwindcss').Config} */
// Colors that change between light and dark are CSS variables defined with
// light-dark() in frontend/input.css, so the theme follows `color-scheme`
// (system preference or the header toggle) with no `dark:` variants.
const v = (name) => `var(--c-${name})`;

module.exports = {
  content: ["./frontend/*.html", "./frontend/*.js"],
  theme: {
    extend: {
      colors: {
        surface: v("surface"),
        brand: v("brand"),
        accent: v("accent"),
        slate: {
          50: v("slate-50"),
          100: v("slate-100"),
          200: v("slate-200"),
          300: v("slate-300"),
          500: v("slate-500"),
          600: v("slate-600"),
          700: v("slate-700"),
          800: v("slate-800"),
          900: v("slate-900"),
        },
        red: {
          50: v("red-50"),
          300: v("red-300"),
          700: v("red-700"),
          800: v("red-800"),
        },
        amber: {
          50: v("amber-50"),
          300: v("amber-300"),
          700: v("amber-700"),
          900: v("amber-900"),
        },
      },
    },
  },
  plugins: [],
};
