import { describe, expect, it } from 'vitest'

/** Aucune police n'est servie (la pile Aptos se replie sur Segoe UI puis la police système). */
describe('aucune police servie', () => {
  it('aucun fichier de police dans src/ ni public/', () => {
    const fonts = Object.keys(
      import.meta.glob(['/src/**/*.{woff,woff2,ttf,otf,eot}', '/public/**/*.{woff,woff2,ttf,otf,eot}']),
    )
    expect(fonts).toEqual([])
  })

  it('aucun @font-face dans les feuilles de style', () => {
    const styles = import.meta.glob<string>('/src/**/*.css', {
      query: '?raw',
      import: 'default',
      eager: true,
    })
    expect(Object.keys(styles).length).toBeGreaterThan(0)
    const withFontFace = Object.entries(styles)
      .filter(([, css]) => /@font-face/i.test(css))
      .map(([path]) => path)
    expect(withFontFace).toEqual([])
  })
})
