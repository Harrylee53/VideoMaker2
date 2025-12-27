import axios from 'axios';

const DEFAULT_API_URL =
  process.env.NODE_ENV === 'production' ? '' : 'http://localhost:8000';

const API_URL = process.env.REACT_APP_API_URL || DEFAULT_API_URL;

const client = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: {
    'Content-Type': 'application/json',
  },
});

export default client;
