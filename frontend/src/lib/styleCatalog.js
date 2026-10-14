// Prefer the curated Chinese scene collection; preserve access to historical assets.
export const isFeaturedStyle = template => (template.image_path || '').includes('/cn-');
export function selectStyles(templates, category = '', expanded = false, search = '') {
 const scoped = templates.filter(t => (!category || category === 'general' || t.category === category) && t.name.includes(search.trim()));
 const featured = scoped.filter(isFeaturedStyle);
 if (!expanded && featured.length && !search.trim()) return featured;
 return [...scoped].sort((a,b) => Number(isFeaturedStyle(b))-Number(isFeaturedStyle(a)));
}
