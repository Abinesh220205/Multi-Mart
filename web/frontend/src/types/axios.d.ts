import "axios";
declare module "axios" {
  interface AxiosRequestConfig { _scope?: string }
}
