export type IconName = 'home' | 'profile' | 'practice' | 'settings' | 'copilot' | 'arrow' | 'plus'

/** 24×24 çizgi ikonlar; renk `currentColor`'dan gelir. */
const PATHS: Record<IconName, readonly string[]> = {
  home: ['M3 10.5 12 3l9 7.5', 'M5 9v11h5v-6h4v6h5V9'],
  profile: ['M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z', 'M4 21a8 8 0 0 1 16 0'],
  practice: ['M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z', 'M5 11a7 7 0 0 0 14 0', 'M12 18v3'],
  settings: [
    'M4 6h9',
    'M17 6h3',
    'M13 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
    'M4 12h3',
    'M11 12h9',
    'M7 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
    'M4 18h11',
    'M19 18h1',
    'M15 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  ],
  copilot: ['M4 5h16v11H9l-5 4V5Z', 'M8 10h8', 'M8 13h5'],
  arrow: ['M5 12h14', 'M13 6l6 6-6 6'],
  plus: ['M12 5v14', 'M5 12h14'],
}

type Props = { name: IconName; size?: number }

export function Icon({ name, size = 18 }: Props) {
  return (
    <svg
      className="icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  )
}
