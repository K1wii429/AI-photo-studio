import test from 'node:test';
import assert from 'node:assert/strict';
import { creativeCategories, selectStyles } from './styleCatalog.js';

test('creative style collection keeps ID photos in their dedicated workflow', () => {
  const templates = [
    { id: 1, category: 'idphoto', name: '标准证件照', image_path: '/files/templates/cn-idphoto.webp' },
    { id: 2, category: 'avatar', name: '自然头像', image_path: '/files/templates/cn-avatar.webp' },
    { id: 3, category: 'professional', name: '职业形象', image_path: '/files/templates/cn-career.webp' },
    { id: 4, category: 'avatar', name: '清透蓝底头像', image_path: '/files/templates/cn-avatar.png' },
  ];
  assert.deepEqual(creativeCategories.map(([code]) => code), ['professional', 'portrait', 'avatar', 'graduation', 'children']);
  assert.deepEqual(selectStyles(templates).map(item => item.id), [2, 3]);
  assert.deepEqual(selectStyles(templates, 'avatar').map(item => item.id), [2]);
  assert.deepEqual(selectStyles(templates, 'idphoto').map(item => item.id), []);
});

test('gallery includes ID references, while studio only contains creative categories', async () => {
  const { selectGalleryStyles, styleDestination } = await import('./styleCatalog.js');
  const templates = [
    {id: 11, category:'idphoto', name:'白底正装', image_path:'/files/templates/cn-idphoto-white-suit-man.png'},
    {id: 12, category:'children', name:'童年日光', image_path:'/files/templates/cn-child-park-boy.png'},
    {id: 13, category:'graduation', name:'红领校园', image_path:'/files/templates/graduation-ai-02-1.png'},
  ];
  assert.deepEqual(selectGalleryStyles(templates, 'idphoto').map(t => t.id), [11]);
  assert.deepEqual(selectStyles(templates).map(t => t.id), [12, 13]);
  assert.deepEqual(selectGalleryStyles(templates, 'children').map(t => t.id), [12]);
  assert.equal(styleDestination(templates[0]), '/id-photo?reference=11');
  assert.equal(styleDestination(templates[1]), '/studio?template=12');
});
