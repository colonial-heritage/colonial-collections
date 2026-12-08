/// <reference path="./yaml.d.ts" />
// Colonial Collections' own video walkthrough: picks the list of videos for the language, copied from version 1 of the datahub
// (colonial-heritage/colonial-collections, branch main) so that version 2
// looks the same. See v2/README.md, "Our own versions of parts".
import {getLocale} from 'next-intl/server';
import {parseWalkthrough} from './schema';
import WalkthroughTabs from './walkthrough-tabs';

// The two lists of videos. They reach this file as text: build-rules.cjs at
// the top of this folder tells the build to read a .yaml file that way, and
// yaml.d.ts tells the type check.
import enYaml from './en.yaml';
import nlYaml from './nl.yaml';

const yamlByLocale: Record<string, string> = {
  en: enYaml,
  nl: nlYaml,
};

function loadVideos(locale: string) {
  const raw = yamlByLocale[locale] ?? yamlByLocale.en;
  return parseWalkthrough(raw, {
    onInvalid: (index, issues) => {
      console.warn(
        `[walkthrough] skipping invalid entry at index ${index} (locale "${locale}"):`,
        issues
      );
    },
  });
}

export default async function Walkthrough() {
  const locale = await getLocale();
  const videos = loadVideos(locale);

  if (videos.length === 0) return null;

  return <WalkthroughTabs videos={videos} />;
}
