type RuntimeConfig = {
  VITE_API_BASE_URL?: string;
  VITE_BACKEND_URL?: string;
};

declare global {
  interface Window {
    __VPSTUDY_CONFIG__?: RuntimeConfig;
  }
}

const runtimeConfig = window.__VPSTUDY_CONFIG__ ?? {};

const getConfigValue = (
  runtimeValue: string | undefined,
  buildValue: string | undefined,
  fallback: string,
) => runtimeValue || buildValue || fallback;

export const API_BASE_URL = getConfigValue(
  runtimeConfig.VITE_API_BASE_URL,
  import.meta.env.VITE_API_BASE_URL,
  '/ai',
);

export const BACKEND_URL = getConfigValue(
  runtimeConfig.VITE_BACKEND_URL,
  import.meta.env.VITE_BACKEND_URL,
  '/backend',
);
