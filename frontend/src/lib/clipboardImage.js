export function imageFromPaste(event) {
  const data = event.clipboardData;
  const item = [...(data?.items || [])].find(entry => entry.kind === 'file' && entry.type.startsWith('image/'));
  const source = item?.getAsFile() || [...(data?.files || [])].find(file => file.type.startsWith('image/'));
  if (!source) return null;
  const extension = source.type === 'image/jpeg' ? 'jpg' : source.type === 'image/webp' ? 'webp' : 'png';
  return new File([source], source.name || `clipboard-image.${extension}`, { type:source.type });
}

export function isEditingText(target) {
  return target instanceof Element && Boolean(target.closest('input:not([type=file]), textarea, select, [contenteditable]'));
}
