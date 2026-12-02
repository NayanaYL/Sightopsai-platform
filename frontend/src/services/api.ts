
import axios from 'axios';

const api = axios.create({
  baseURL: 'http://127.0.0.1:8000/api',
  timeout: 15000,

  headers: {
    'Content-Type': 'application/json'
  }
});


api.interceptors.request.use(
  (config) => {

    const token =
      sessionStorage.getItem('access_token');

    if (token) {
      config.headers.Authorization =
        `Bearer ${token}`;
    }

    return config;
  },

  (error) => Promise.reject(error)
);


api.interceptors.response.use(
  (response) => response,

  (error) => {

    const isLoginRequest =
      error.config?.url?.includes('/auth/login');

    if (
      error.response?.status === 401 &&
      !isLoginRequest
    ) {

      sessionStorage.removeItem('access_token');

      if (window.location.pathname !== '/login') {
        window.location.replace('/login');
      }
    }

    return Promise.reject(error);
  }
);


export default api;
