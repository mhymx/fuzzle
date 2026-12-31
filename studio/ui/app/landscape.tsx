export function Landscape() {
  return (
    <svg
      className="land"
      viewBox="0 0 530 220"
      preserveAspectRatio="xMaxYMax slice"
      aria-hidden
    >
      <defs>
        <linearGradient id="mist" x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".48" />
          <stop offset="1" stopColor="currentColor" stopOpacity=".09" />
        </linearGradient>
        <path
          id="tree"
          d="M0 0L-3 10 -1 9 -7 17 -3 16 -9 24 -4 22 -12 32 -6 30 -14 39 -8 37 -16 46 -4 44 -3 54 3 54 2 45 15 46 9 38 13 39 6 30 11 31 4 22 9 24 3 15 6 16 1 8 3 10Z"
        />
      </defs>
      <circle cx="385" cy="78" r="48" fill="var(--sun)" />
      <path
        d="M50 180L170 112L191 118 248 93 274 98 318 78 359 66 413 94 428 101 468 93 535 124V220H0"
        fill="var(--paper)"
        opacity=".7"
      />
      <path
        d="M50 180L170 112L191 118 248 93 274 98 318 78 359 66 413 94 428 101 468 93 535 124V220H0"
        fill="url(#mist)"
      />
      <path
        d="M90 197L145 157 221 140 293 105 351 125 383 137 427 126 504 95 535 83V220H40"
        fill="currentColor"
        opacity=".26"
      />
      <path
        d="M0 217Q100 192 187 166T316 152 420 137L535 124V220H0"
        fill="var(--paper)"
        opacity=".82"
      />
      <g
        fill="none"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.7"
      >
        <path d="M235 62q6 -1 9 4 3 -6 10 -7m6 -11q6 0 9 3 4 -6 10 -6m-3 28q4 -1 7 2 3 -4 6 -4" />
      </g>
      <g fill="currentColor" opacity=".52">
        {Array.from({ length: 70 }, (_, i) => (
          <use
            key={i}
            href="#tree"
            transform={
              "translate(" +
              (138 + i * 6) +
              " " +
              (195 -
                i * 0.88 -
                7 * Math.sin(i * 0.18) -
                i * 0.33 * Math.abs(Math.sin(i * 13))) +
              ") scale(" +
              (0.23 + i * 0.007) +
              ")"
            }
          />
        ))}
        <path d="M130 220L258 192 390 178 540 141V230Z" />
      </g>
      <g fill="currentColor">
        {Array.from({ length: 27 }, (_, i) => (
          <use
            key={i}
            href="#tree"
            transform={
              "translate(" +
              (270 + i * 10) +
              " " +
              (212 - i * 2.9 - i * 2.3 * Math.abs(Math.sin(i * 7))) +
              ") scale(" +
              (0.27 + i * 0.064) +
              ")"
            }
          />
        ))}
        <path d="M214 220Q380 193 531 160V221Z" />
      </g>
    </svg>
  );
}
