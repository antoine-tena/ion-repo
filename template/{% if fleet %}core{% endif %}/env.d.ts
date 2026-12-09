// What `siteConfig` (config.mjs) gives each page of a site, from its site.toml.
interface ImportMetaEnv {
  readonly FLEET_SLUG: string;
  readonly FLEET_LANGUAGES: readonly string[];
  readonly FLEET_STUDIO: string;
}
