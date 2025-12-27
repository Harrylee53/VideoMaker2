import client from './client';

export const getChangelogs = () => client.get('/changelogs');

export const getChangelog = (filename) => client.get(`/changelogs/${filename}`);
