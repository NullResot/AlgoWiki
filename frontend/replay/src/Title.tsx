/* The title is drawn on a pixel grid, including the stepped bevels. */
const two = 'M1 0H7V1H8V4H7V5H5V6H3V7H2V8H8V10H0V7H1V6H2V5H4V4H6V2H2V3H0V1H1Z'
const zero = 'M1 0H7V1H8V9H7V10H1V9H0V1H1ZM2 2V6H3V5H4V4H5V3H6V2ZM6 8V5H5V6H4V7H3V8Z'
const six = 'M2 0H7V2H3V3H2V4H7V5H8V9H7V10H1V9H0V2H1V1H2ZM2 6V8H6V6Z'
const glyphs = [
  // 年
  'M3 0H5V2H15V4H10V6H15V8H10V11H16V13H10V16H8V13H0V11H2V6H8V4H4V5H3V6H2V7H0V5H1V4H2V2H3ZM4 8V11H8V8Z',
  // 度
  'M7 0H9V1H10V2H16V3.6H4V12H3V15H2V16H0V14H1V11H2V2H8V1H7ZM6 3.6H8V4.8H12V3.6H14V4.8H16V6.2H14V8.6H6V6.2H4V4.8H6ZM8 6.2V7.3H12V6.2H8ZM5 9.7H15V11H14V12H13V13H12V13.5H14V14.3H16V16H13V15.3H11V14.5H9V15.3H7V16H4V14.3H6V13.5H8V13H7V12H6V11H5ZM8.6 11V11.8H9.4V12.3H10.6V11.8H11.4V11Z',
  // 刷
  'M1 0.5H10V5.6H3V12H2V15H1V16H0V11H1ZM3 2.2V4H8V2.2ZM6 5.6H7.7V7.5H10.3V14H8.7V9.2H7.7V16H6V9.2H5V7.5H6ZM11.4 2.5H13V12H11.4ZM14 0H16V15H15V16H12V14H14Z',
  // 题
  'M1 0.5H7.5V7H1ZM2.8 2V3H5.8V2ZM2.8 4.5V5.5H5.8V4.5ZM0 8H8V9.7H5.5V11H7.5V12.5H5.5V13.5H7V14H16V16H6V15H4V14H3V13H2.5V15H2V16H0V14H1V10.5H2.7V11H3.7V9.7H0ZM8.5 0.5H16V2.2H13V3.5H15.5V10H13.8V5H10.5V10H8.8V3.5H11V2.2H8.5ZM11.5 6H13V10.5H14.5V11.5H16V13H14V12H13V11H12V12H11V13H8V11.5H10V10.5H11.5Z',
  // 报
  'M3 0H5V3H7V5H5V7.5H7V9.5H5V15H4V16H1V14H3V10H0V8H3V5H0V3H3ZM7.5 0.5H15.5V5H14.5V6H11V4.4H13.5V2.4H9.5V7H15.5V10H15V11H14V12.5H15V13.5H16V16H15V15H14V14.5H13V13.5H12.5V14.5H12V15.5H10V13.5H11V12H10.5V11H9.5V16H7.5ZM9.5 8.7V9.5H11.5V10.5H12.7V9.5H13.5V8.7Z',
  // 告
  'M3 0H5V2H7V0H9V2H15V4H9V6H16V8H0V6H7V4H4V5H3V5.5H1V4H2V2H3ZM2 9.5H14V16H12V15.5H4V16H2ZM4 11.3V13.7H12V11.3Z',
]

export function Title() {
  return (
    <h1 className="pixel-title">
      <span className="sr-only">2026 年度刷题报告</span>
      <svg className="year-art" viewBox="-10 -1 58 13" fillRule="evenodd" aria-hidden="true">
        <defs>
          <linearGradient id="sun" x2="0%" y2="100%">
            <stop stopColor="#fff6a2" offset="0%" />
            <stop stopColor="#ffe479" offset="12%" />
            <stop stopColor="#ffdf63" offset="46%" />
            <stop stopColor="#ffce43" offset="47%" />
            <stop stopColor="#ffbb34" offset="100%" />
          </linearGradient>
          <g id="year">
            {[two, zero, two, six].map((d, i) => (
              <path key={i} d={d} transform={'translate(' + i * 10 + ')'} />
            ))}
          </g>
          <path id="glint" d="M2 0H3V1.4H3.7V2H5V3H3.7V3.6H3V5H2V3.6H1.3V3H0V2H1.3V1.4H2Z" />
        </defs>
        <g shapeRendering="crispEdges">
          <use href="#year" y="1.15" stroke="#071241" strokeWidth=".8" fill="#071241" />
          <use href="#year" y=".7" fill="#d97027" />
          <use href="#year" y=".32" fill="#ff9e27" />
          <use href="#year" fill="url(#sun)" />
          <g fill="#ffda55">
            <use href="#glint" transform="translate(-7.4 3.8) scale(.78)" />
            <use href="#glint" transform="translate(41.6 2) scale(.8)" />
            <use href="#glint" transform="translate(40.5 7.4) scale(.41)" />
            <use href="#glint" transform="translate(-4 1) scale(.36)" />
          </g>
        </g>
      </svg>
      <svg
        className="title-art"
        shapeRendering="crispEdges"
        viewBox="-1 -1 113 20.5"
        fillRule="evenodd"
        aria-hidden="true"
      >
        <defs>
          <g id="title">
            {glyphs.map((d, i) => (
              <path key={i} d={d} transform={'translate(' + i * 19 + ')'} />
            ))}
          </g>
        </defs>
        <use href="#title" y="1.65" fill="#070e3a" stroke="#070e3a" strokeWidth=".55" />
        <use href="#title" y=".8" fill="#6386e5" />
        <use href="#title" fill="#fff" />
      </svg>
    </h1>
  )
}
