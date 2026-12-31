# @quadriviumpress/eleventy-reader

Shared viewer, navigation, styles and search interface for
[QuadriviumPress Eleventy textbooks](https://github.com/QuadriviumPress/bindery/blob/main/doc/eleventy.md).
Install as a direct dependency of the book alongside its locked MiniSearch version.

In the Eleventy configuration, call `addReader` with the source family
(`cnxml`, `latex` or `markdown`). The reader preserves the asset URLs used
by the book templates and offline caches.

```js
import { addReader } from '@quadriviumpress/eleventy-reader';

export default function (eleventyConfig) {
  addReader(eleventyConfig, 'latex');
}
```

See [NOTICE.md](NOTICE.md) for attribution.
