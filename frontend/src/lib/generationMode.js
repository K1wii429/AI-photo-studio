export function generationMode(category, route, routes = []) {
  if (category === 'idphoto') {
    return { route: 'local', label: '本地 · 证件照抠图合成', mock: false }
  }
  return {
    route,
    label: route === 'cloud' ? '云端 · Qwen API' : '本地 · 扩散模型',
    mock: !!routes.find((item) => item.value === route)?.mock,
  }
}
