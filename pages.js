// GitHub Pages has no Python process. Only the five selected photos need fetching.
window.staticGame = (() => {
  let deck
  async function report() {
    const response = await fetch('deck.json')
    if (!response.ok) throw Error('Deck unavailable')
    deck = await response.json()
    return {report: deck.report, available: deck.cards.length}
  }

  function start() {
    const remaining = deck.cards.slice()
    const match = []
    while (remaining.length && match.length < 5) {
      const i = Math.floor(Math.random() * remaining.length)
      const [id, author, state, city, actual, guess] = remaining[i]
      remaining[i] = remaining[remaining.length - 1]
      remaining.pop()
      if (match.some(c => c.author === author || c.state === state)) continue
      match.push({id, author, state, city, actual, guess, src: 'photos/' + id.slice(-2) + '/' + id + '.jpg'})
    }
    if (match.length !== 5) throw Error('Insufficient locations')
    return match
  }

  function distance(a, b) {
    const rad = Math.PI / 180
    const h = Math.sin((a[0] - b[0]) * rad / 2) ** 2 +
      Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin((a[1] - b[1]) * rad / 2) ** 2
    return 12742 * Math.asin(Math.sqrt(Math.min(1, h)))
  }

  function score({city, state, actual, guess}, pin) {
    return {city, state, actual, guess, pin, player: distance(pin, actual), model: distance(guess, actual)}
  }

  return {report, start, score}
})()
