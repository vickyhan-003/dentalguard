import axios from 'axios';
export const api=axios.create({baseURL:'/api/v1',timeout:35000});
api.interceptors.request.use(config=>{const token=localStorage.getItem('dentalguard_token');if(token)config.headers.Authorization=`Bearer ${token}`;return config});
api.interceptors.response.use(r=>r,e=>{if(e.response?.status===401)localStorage.removeItem('dentalguard_token');return Promise.reject(e)});

