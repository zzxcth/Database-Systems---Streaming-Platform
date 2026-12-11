import axios from 'axios';
import { profiles, movies } from '../data/mockData';
export const mockMode = import.meta.env.VITE_USE_MOCK !== 'false';
const api = axios.create({baseURL: import.meta.env.VITE_API_URL || 'http://localhost:5001/api',timeout:10000});
api.interceptors.response.use(r => r, e => Promise.reject(new Error(e.response?.data?.error || e.message)));
export const writesEnabled = mockMode;
export const pipelineEnabled = false;
const get = async (path) => (await api.get(path)).data;
const post = async (path, data) => (await api.post(path,data)).data;
const readRatings = () => JSON.parse(localStorage.getItem('streamly-ratings') || '[]');
export const getProfiles = async () => mockMode ? profiles : get('/profiles');
export const getTitles = async () => mockMode ? movies : get('/titles');
export const getTitle = async (id) => mockMode ? movies.find(m=>String(m.id)===String(id)) : get(`/titles/${id}`);
export const getRecommendations = async (id) => mockMode ? [1,3,5].map((_,i)=>({...movies[(i+Number(id)-1)%movies.length],score:[.92,.87,.81][i]})) : get(`/recommendations/${id}`);
export const getRatings = async (id) => mockMode ? readRatings().filter(r=>String(r.profile_id)===String(id)) : get(`/ratings/${id}`);
export async function saveRating(profile_id,title_id,rating){
 if(!mockMode) return post('/ratings',{profile_id,title_id,rating});
 const movie=movies.find(m=>String(m.id)===String(title_id));
 const row={profile_id,title_id,rating,title:movie?.title};
 localStorage.setItem('streamly-ratings',JSON.stringify([...readRatings().filter(r=>!(String(r.profile_id)===String(profile_id)&&String(r.title_id)===String(title_id))),row]));
 return row;
}
export const getStatistics = async () => mockMode ? {titles:movies.length,profiles:profiles.length,recommendations:null,coverage:null,lastTrained:null,pipelineStatus:'Not connected (demo)'} : get('/statistics');
export const runPipeline = async () => {if(mockMode) throw new Error('ML pipeline is not connected in demo mode.'); return post('/pipeline/run',{});};
