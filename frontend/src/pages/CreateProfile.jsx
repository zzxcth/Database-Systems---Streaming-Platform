import {useState} from 'react';
import {Link, useNavigate} from 'react-router-dom';
import {createProfile} from '../services/api';
import '../styles/login.css';

export default function CreateProfile() {
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [language, setLanguage] = useState('English');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault(); setError(''); setBusy(true);
    try {await createProfile(name, language); navigate('/profiles', {replace:true});}
    catch(e) {setError(e.message);} finally {setBusy(false);}
  }
  return <main className="login-page"><form className="login-card" onSubmit={submit}>
    <h1>Add a profile</h1>
    <label>Profile name<input required maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>
    <label>Language<input required maxLength={50} value={language} onChange={e=>setLanguage(e.target.value)}/></label>
    {error && <p role="alert">{error}</p>}
    <button className="primary" disabled={busy}>{busy ? 'Saving…' : 'Create profile'}</button>
    <Link to="/profiles">Cancel</Link>
  </form></main>;
}
