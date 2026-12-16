// Local looks are editable directions, never template IDs or generated results.
export const looks = [
  {
    id: 'tide', name: '蓝调时刻', category: 'portrait', position: '68%',
    prompt: '蓝调时刻的海岸，风吹起发丝。用夕阳勾勒脸部轮廓，深蓝海面柔和虚化，保留自然肤质和本人五官。'
  },
  {
    id: 'sunlight', name: '日落花园', category: 'portrait', position: '76%',
    prompt: '日落时分的山间花园，暖阳穿过树叶，浅色针织衣，回眸看向镜头，拍出自然松弛的胶片写真。'
  },
  {
    id: 'rim', name: '侧光剪影', category: 'avatar', position: '73%',
    prompt: '深色背景，微微抬头的侧面近景，用暖色轮廓光点亮发丝与鼻梁，保留眼神和面部特征，构图适合方形头像。'
  },
  {
    id: 'campus', name: '毕业季', category: 'graduation', position: '74%',
    prompt: '校园林荫道上，穿黑色学士服、戴学士帽，回头微笑，逆光下树梢泛着金色，远处校园建筑虚化。'
  },
  {
    id: 'noir', name: '黑金肖像', category: 'professional', position: '65%',
    prompt: '黑色西装与暗色影棚，手轻托下颌，柔和侧光勾勒轮廓，眼神自信沉稳，保留自然肤质和真实五官。'
  },
  {
    id: 'business', name: '窗边商务', category: 'professional', position: '50%',
    prompt: '身穿深灰西装与白衬衫，坐在工作室窗边，自然光从侧面照亮面部，灰调背景，沉静自信的半身职业肖像。'
  },
  {
    id: 'garden', name: '晴日漫步', category: 'portrait', position: '50%',
    prompt: '植物园里的自然光人像，白色衬衣，微风与斑驳绿荫，柔和散景与轻松自然的表情。'
  },
  {
    id: 'profile', name: '简约头像', category: 'avatar', position: '50%',
    prompt: '中性灰背景，深色西装，白色开领衬衫，自然微笑看向镜头，明亮均匀的正面光线，头肩居中。'
  }
].map(look => ({ ...look, image: '/images/' + look.id + '.webp' }))

export const slides = looks.slice(0, 5)
// The comparison uses an actual edit of the public profile sample.
export const coast = {
  id:'coast', name:'海边暮色', category:'portrait', image:'/images/qwen-coast.jpg',
  prompt:'将西装职业照改成电影感的海边蓝调时刻人像。换为深藏青色高领针织衫，背景是虚化的深蓝色海面与远山，画面右侧有一线橙色落日照亮头发轮廓。人物自然平视，五官和发型保持原样。竖构图，半身特写，无文字。'
}
export const createWith = look => ({ path: '/studio', query: { category: look.category, look: look.id } })
export function initialLook(query) {
  if (query.template) return null
  return [...looks,coast].find(look => look.id === query.look && look.category === query.category) || null
}

export const gels = [
  { id:'amber', name:'琥珀', color:'#ffb96c' },
  { id:'day', name:'日光', color:'#fff8ec' },
  { id:'ice', name:'月蓝', color:'#79bcff' },
  { id:'rose', name:'玫瑰', color:'#ff9fb6' }
]

export function lightDirection(x,y) {
  const horizontal = x < 35 ? '左' : x > 65 ? '右' : ''
  const vertical = y < 35 ? '上' : y > 65 ? '下' : ''
  return (horizontal + vertical || '正前') + '方'
}

// The URL holds only a public sample and numeric light controls, never user input.
export function lightPrompt(query) {
  const gel = gels.find(gel => gel.id === query.gel)
  const values = [query.x, query.y, query.power]
  if (!gel || !values.every(v => typeof v === 'string' && /^(100|[1-9]?\d)$/.test(v))) return ''
  const [x,y,power] = values.map(Number)
  if (!power) return ''
  const intensity = power < 35 ? '微弱' : power < 70 ? '柔和' : '明亮'
  return '从画面' + lightDirection(x,y) + '加入' + intensity + '的' + gel.name + '色补光，保持面部细节自然。'
}
