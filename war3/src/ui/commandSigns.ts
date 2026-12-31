// Shared orders use flat silhouettes on a 24-unit grid. Keep them independent
// of faction art, command slots, languages and keyboard layouts.
const signs = {
  move: ['#87e6a0', 'M3 10 22 2 14 21 11 13Z'],
  stop: ['#ffd18a', 'M4 4H20V20H4Z'],
  hold: [
    '#98ccff',
    'M12 1 21 5V11Q21 18 12 23 3 18 3 11V5ZM6 7V11Q6 16 12 19.5 18 16 18 11V7L12 4.5ZM8 10H16V13H8Z',
  ],
  attack: ['#ff887a', 'M22 2 21 8 13 16 15 18 13 20 10 17 5 22 2 19 7 14 4 11 6 9 8 11 16 3Z'],
  patrol: ['#8adfef', 'M2 7 9 1V5H21V9H9V13ZM21 16 14 22V18H2V14H14V10Z'],
  skills: ['#ffda69', 'M3 9 12 2 21 9V14L12 7 3 14ZM3 17 12 10 21 17V22L12 15 3 22Z'],
  build: ['#f2d5a5', 'M3 7Q8 0 14 3L18 7 17 8 19 10 20 9 23 12 18 17 15 14 16 13 14 11 4 21 1 18 11 8 9 6Z'],
  repair: ['#c7daf0', 'M21 6A7 7 0 0 1 12 15L5 22A2.5 2.5 0 0 1 1.5 18.5L9 11A7 7 0 0 1 18 2L13 7 16 10Z'],
  gather: ['#e2c382', 'M1 4Q6 2 11 4L13 2 16 5 15 6Q21 10 22 18L12 10 4 22 1 19 9 8Z'],
  rally: ['#9be3b0', 'M4 2H7V22H4ZM8 3Q12 1 15 3T22 3V13Q18 15 15 13T8 13Z'],
  back: ['#d7e3f8', 'M2 10 11 2V7H15Q22 7 22 15V21H18V15Q18 11 14 11H11V17Z'],
  cancel: ['#ff9686', 'M3 6 6 3 12 9 18 3 21 6 15 12 21 18 18 21 12 15 6 21 3 18 9 12Z'],
  speed: ['#f6d995', 'M2 4 12 12 2 20ZM12 4 22 12 12 20Z'],
} as const

export type CommandSign = keyof typeof signs

export function appendSign(button: HTMLButtonElement, sign: CommandSign) {
  const [color, shape] = signs[sign]
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('aria-hidden', 'true')
  const path = document.createElementNS(ns, 'path')
  path.setAttribute('d', shape)
  path.setAttribute('fill', color)
  path.setAttribute('fill-rule', 'evenodd')
  svg.append(path)
  button.dataset.sign = sign
  button.append(svg)
}
