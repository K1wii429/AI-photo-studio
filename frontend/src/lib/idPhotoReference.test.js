import test from 'node:test';
import assert from 'node:assert/strict';
import { idReferenceSettings } from './idPhotoReference.js';

test('ID references set clothing and background without adopting a reference identity', () => {
 assert.deepEqual(idReferenceSettings({category:'idphoto',image_path:'/files/templates/cn-idphoto-white-suit-man.png'}),{outfit:'dark_suit',background:'white'});
 assert.deepEqual(idReferenceSettings({category:'idphoto',image_path:'/files/templates/cn-avatar.png'}),{outfit:'white_shirt',background:'blue'});
 assert.equal(idReferenceSettings({category:'avatar',image_path:'/files/templates/cn-avatar-natural.webp'}),null);
 assert.deepEqual(idReferenceSettings({category:'idphoto',image_path:'/files/templates/custom.png'}),{outfit:'original',background:'white'});
});
