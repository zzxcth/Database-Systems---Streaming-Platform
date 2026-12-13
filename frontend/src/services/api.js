import axios from 'axios';
export const mockMode = false;
export const writesEnabled = false;
export const pipelineEnabled = false;
const api = axios.create({baseURL: '/api', timeout: 10000});
api.interceptors.response.use(r => r, e => {
  const error = new Error(e.response?.data?.error || e.message);
  error.status = e.response?.status;
  return Promise.reject(error);
});
const get = async path => (await api.get(path)).data;
const post = async (path, data) => (await api.post(path, data)).data;
export const login = (email, password) => post('/auth/login', {email, password});
export const logout = () => post('/auth/logout', {});
export const getMe = () => get('/auth/me');
export const getProfiles = () => get('/profiles');
export const getTitles = () => get('/titles');
export const getTitle = id => get(`/titles/${id}`);
export const getRecommendations = id => get(`/recommendations/${id}`);
export const getRatings = id => get(`/ratings/${id}`);
export const saveRating = (profile_id, title_id, rating) => post('/ratings', {profile_id, title_id, rating});
export const getStatistics = () => get('/statistics');
export const runPipeline = () => post('/pipeline/run', {});

export const register = (email, password) => post('/auth/register', {email, password});
export const createProfile = (name, language) => post('/profiles', {name, language});
