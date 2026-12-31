// The public anon key identifies the project. Only the Edge Function can access the deck.
window.hostedGame = (() => {
  const url = 'https://hvbsvedxnesplzgfooym.supabase.co/functions/v1/play'
  const anon = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imh2YnN2ZWR4bmVzcGx6Z2Zvb3ltIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTg3MTU1OTQsImV4cCI6MjExNDI5MTU5NH0._evyvtJLZLR54PrYObJJlHJdoiVzj7H0ZVFRvJhYJTs'
  let token
  async function play(action, turn, pin) {
    const response = await fetch(url, {
      method: 'POST',
      headers: {'Content-Type':'application/json', Authorization:'Bearer '+anon, apikey:anon},
      body: JSON.stringify({action, token, turn, pin})
    })
    if (!response.ok) throw Error('Game service returned '+response.status)
    return action === 'photo' ? response.blob() : response.json()
  }

  async function start() {
    const match = await play('start')
    token = match.token
    return match.authors.map(author => ({author}))
  }

  return {start, photo: turn => play('photo', turn), score: (turn,pin) => play('guess',turn,pin)}
})()
