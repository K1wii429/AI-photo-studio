// The gallery may show ID references, but creation uses a dedicated ID workflow.
export const creativeCategories = [
 ['professional', '职业照'], ['portrait', '艺术写真'],
 ['avatar', '头像'], ['graduation', '毕业纪念'], ['children', '儿童照']
];
export const galleryCategories = [['idphoto', '证件照'], ...creativeCategories];
// The older blue-background avatar sample reads as an ID photo. Keep it in the
// historical template data, but leave it out of the public creative collection.
export const isCreativeStyle = template => creativeCategories.some(([code]) => code === template.category)
 && !(template.image_path || '').endsWith('/cn-avatar.png');
export const isFeaturedStyle = template => (template.image_path || '').includes('/cn-');
export function selectStyles(templates, category = '', searchOrExpanded = '', maybeSearch = '') {
 const expanded = typeof searchOrExpanded === 'boolean' ? searchOrExpanded : true;
 const query = String(typeof searchOrExpanded === 'boolean' ? maybeSearch : searchOrExpanded || '').trim();
 const scoped = (templates || []).filter(t => isCreativeStyle(t) && (!category || category === 'general' || t.category === category) && t.name.includes(query));
 const sorted = [...scoped].sort((a,b) => Number(isFeaturedStyle(b))-Number(isFeaturedStyle(a)));
 if (!expanded && !query) {
  const featured = sorted.filter(isFeaturedStyle);
  if (featured.length) return featured;
 }
 return sorted;
}
export function selectGalleryStyles(templates, category = '', search = '') {
 const query = String(search || '').trim();
 return (templates || []).filter(t => galleryCategories.some(([code]) => code === t.category)
  && (!category || t.category === category) && t.name.includes(query))
  .sort((a,b) => Number(isFeaturedStyle(b))-Number(isFeaturedStyle(a)));
}
export const styleDestination = template => template.category === 'idphoto'
 ? '/id-photo?reference=' + template.id : '/studio?template=' + template.id;
