const combinations = {
 'cn-avatar.png': ['white_shirt', 'blue'],
 'cn-idphoto-studio.webp': ['white_shirt', 'blue'],
 'cn-idphoto-blue-man.png': ['white_shirt', 'blue'],
 'cn-idphoto-white-suit-man.png': ['dark_suit', 'white'],
 'cn-idphoto-blue-suit-woman.png': ['dark_suit', 'blue'],
};

export function idReferenceSettings(template) {
 if (template?.category !== 'idphoto') return null;
 const [outfit, background] = combinations[(template.image_path || '').split('/').pop()] || ['original', 'white'];
 return {outfit, background};
}
