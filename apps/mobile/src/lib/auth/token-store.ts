/** iOS and Android: the refresh token is kept in the Keychain / Keystore. */
import * as SecureStore from "expo-secure-store";

import type { TokenStore } from "../api/client";

const KEY = "archnova.refreshToken";

export const tokenStore: TokenStore = {
  load: () => SecureStore.getItemAsync(KEY),
  save: (token) => SecureStore.setItemAsync(KEY, token),
  clear: () => SecureStore.deleteItemAsync(KEY),
};
