/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        poli: {
          petroleo:  '#00662E',
          turquesa:  '#009240',
          verde:     '#FFD400',
          blanco:    '#FFFFFF',
          gris:      '#F3FAF5',
          gris2:     '#E3F4E8',
          oscuro:    '#004D22',
        },
      },
      fontFamily: {
        sans: ['Inter', 'Segoe UI', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
