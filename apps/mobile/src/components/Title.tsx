import Head from "expo-router/head";

/** Sets the browser tab title on the web (no effect on native screens). */
export function Title({ children }: { children: string }) {
  return (
    <Head>
      <title>{`${children} · ArchNova`}</title>
    </Head>
  );
}
