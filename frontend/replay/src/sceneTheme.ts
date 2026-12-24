import { scenes, type Scene } from '../shared/memories.ts'
const colors = [
  '#ffd851',
  '#ffbb89',
  '#ffafd7',
  '#ff8655',
  '#88f3ff',
  '#bce3ff',
  '#ffce7c',
  '#ffda59',
  '#ffac68',
  '#b2ceff',
  '#c4baff',
  '#65efcd',
  '#ff96a8',
  '#ffdb57',
  '#7cf1ff',
  '#ffd083',
  '#ffcb74',
  '#7affe1',
  '#ffac73',
  '#ffe475',
  '#ffe999',
  '#76e6fc',
  '#ff9963',
  '#b4caff',
]

export function toneFor(scene: Scene) {
  return colors[scenes.indexOf(scene)]
}
export function sheet(scene: Scene) {
  return '/replay/scenes/' + (Math.floor(scenes.indexOf(scene) / 4) + 1) + '.webp'
}
