// Camera state has an explicit generation: late permission replies are always stopped.
export function createCameraSession(getMedia) {
  let generation = 0
  let current = null
  function stop() {
    generation++
    current?.getTracks().forEach(track => track.stop())
    current = null
  }
  async function open() {
    stop()
    const expected = generation
    const acquired = await getMedia()
    if (generation !== expected) {
      acquired.getTracks().forEach(track => track.stop())
      return null
    }
    current = acquired
    return acquired
  }
  return {open, stop}
}
