const DEV_API_URL = 'http://localhost:8000';
const PROD_API_URL = 'https://api.receiptsai.app';

export const API_BASE_URL = __DEV__ ? DEV_API_URL : PROD_API_URL;
