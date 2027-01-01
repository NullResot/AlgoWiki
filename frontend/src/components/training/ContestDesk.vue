<template>
  <svg viewBox="0 0 328 300" fill="none" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="desk-surface" x2=".65" y2=".95">
        <stop stop-color="#459985" /><stop offset="1" stop-color="#195a56" />
      </linearGradient>
      <linearGradient id="desk-case" x2="1" y2=".2">
        <stop stop-color="#aacbc9" /><stop offset="1" stop-color="#e6fff8" />
      </linearGradient>
      <radialGradient id="desk-yellow" cx=".28" cy=".2" r=".86">
        <stop stop-color="#fff1ae" /><stop offset=".45" stop-color="#ffcf61" /><stop offset="1" stop-color="#eb8831" />
      </radialGradient>
      <radialGradient id="desk-red" cx=".3" cy=".18" r=".85">
        <stop stop-color="#ffbaa1" /><stop offset=".6" stop-color="#ff7c64" /><stop offset="1" stop-color="#d8534d" />
      </radialGradient>
      <radialGradient id="desk-mint" cx=".28" cy=".13" r=".88">
        <stop stop-color="#dbffef" /><stop offset=".5" stop-color="#69ecc2" /><stop offset="1" stop-color="#0aab91" />
      </radialGradient>
      <pattern id="desk-keys" width="9" height="8" patternUnits="userSpaceOnUse">
        <rect x="0" y="0" width="7.6" height="6.5" rx="1.1" fill="#2c5c65" />
      </pattern>
    </defs>
    <g stroke="#8ce9cc" stroke-width="1" opacity=".22">
      <path d="M4 113 98 57l137 20 83 55-31 96-102 58L68 259 4 113l127 50 104-86 52 151-156-65-33-106-30 202 167-182" stroke-dasharray="4 6" />
      <circle v-for="[x,y] in [[4,113],[98,57],[235,77],[318,132],[287,228],[185,286],[68,259],[131,163]]" :key="x" :cx="x" :cy="y" r="4" fill="#6de6bc" />
    </g>
    <path fill="#052e35" opacity=".38" d="m10 208 144-66 160 49-145 83Z" />
    <path fill="#124945" d="m12 191 157 72 143-78v9l-143 78-157-72Z" />
    <path fill="url(#desk-surface)" stroke="#63b39c" d="m12 191 148-71 152 65-143 78Z" />
    <path d="M246 84q3 30-13 56t-3 44m54-65c-20 34-63 25-54 65M202 112c14 29 41 34 28 72" stroke="#cbf6dd" stroke-width="1.15" />
    <path d="M248 88c-19-5-35-29-32-49a31.5 31.5 0 0 1 63 8c-1 19-15 35-31 41l4 6-9-1Z" fill="url(#desk-yellow)" />
    <path d="M204 117c-15-3-36-18-38-39a28 28 0 1 1 56-5c2 20-4 34-18 44l4 4-8 2Z" fill="url(#desk-red)" />
    <path d="M282 127c-18-10-29-29-24-48a28 28 0 0 1 56 7c-2 18-14 35-32 41l3 6-8-2Z" fill="url(#desk-mint)" />
    <g stroke="#fff" stroke-linecap="round" opacity=".8" stroke-width="4">
      <path d="M229 36q3-10 13-13m-65 48q1-9 12-13m81 22q3-10 13-12" />
    </g>
    <g fill="#fff" font-size="25" font-weight="700" font-family="system-ui" text-anchor="middle">
      <text x="195" y="92" transform="rotate(-12 195 92)">A</text>
      <text x="248" y="59" fill="#81501b">B</text>
      <text x="284" y="101" fill="#07534b" transform="rotate(13 284 101)">C</text>
    </g>
    <path d="m48 204 82-40 114 37-85 51Z" fill="#144a48" opacity=".62" />
    <path d="M70 98q-2-12 9-9l113 29q8 2 9 10l13 75-130-30Z" fill="#89b5ba" />
    <path d="M64 99q-2-12 8-9l116 30q7 2 8 10l13 74-131-31Z" fill="#092e3a" stroke="#caeee6" stroke-width="2.5" />
    <g transform="matrix(1 .25 .17 1 75 102)">
      <rect width="111" height="60" rx="2" fill="#124255" />
      <path d="M0 10h111" stroke="#39727b" />
      <circle cx="6" cy="5" r="2" fill="#ff806d" /><circle cx="13" cy="5" r="2" fill="#eff094" /><circle cx="20" cy="5" r="2" fill="#6ce3bc" />
      <g stroke-width="3.3" stroke-linecap="round">
        <path d="M9 20h17m5 0h19M19 34h11m5 0h18" stroke="#ffc957" />
        <path d="M13 27h20m5 0h7M13 41h15M9 48h6" stroke="#aae4e5" />
        <path d="M59 20h9M32 41h10" stroke="#65dab4" />
      </g>
      <rect x="69" y="24" width="32" height="26" rx="5" fill="#0d6d61" />
      <path d="m77 37 6 6 11-13" stroke="#8afccb" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" />
    </g>
    <path d="m31 203 47-30 132 31-57 42-120-36q-3-1-2-7" fill="#759ca6" />
    <path d="m31 203 47-30 132 31-55 36Z" fill="url(#desk-case)" />
    <path d="m155 240 55-36v6l-57 36Z" fill="#487d84" />
    <rect width="106" height="33" rx="2" transform="matrix(1 .268 -.85 .574 80 177)" fill="url(#desk-keys)" />
    <path d="m92 211 14-9 31 8-14 10Z" fill="#96bebe" />
    <path d="m218 175 16-8 14 6-16 9-14-6Z" fill="#0a383b" />
    <path d="m218 171 16-8 14 6-16 9-14-6Z" fill="#99cec1" />
    <g fill="#f3f7cd">
      <path d="m122 35 3 9 9 3-9 2-3 10-2-10-9-2 9-3ZM267 189l2 7 8 2-8 3-2 7-2-7-7-3 7-2ZM34 135l2 7 7 2-7 2-2 7-2-7-7-2 7-2Z" />
    </g>
  </svg>
</template>
