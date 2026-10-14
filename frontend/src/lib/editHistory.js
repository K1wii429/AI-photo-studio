export function createHistory(initial) {
  let states = [structuredClone(initial)]
  let index = 0
  return {
    get value() { return structuredClone(states[index]) },
    get canUndo() { return index > 0 },
    get canRedo() { return index < states.length - 1 },
    apply(value) {
      if (JSON.stringify(value) === JSON.stringify(states[index])) return this.value
      states = states.slice(0, index + 1)
      states.push(structuredClone(value))
      index++
      return this.value
    },
    undo() { if (this.canUndo) index--; return this.value },
    redo() { if (this.canRedo) index++; return this.value },
  }
}
