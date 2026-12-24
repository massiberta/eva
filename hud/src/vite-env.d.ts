/// <reference types="vite/client" />

declare module "*.css" {
  const styles: Record<string, string>;
  export default styles;
}

interface ImportMetaEnv {
  readonly VITE_EVA_WS_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}