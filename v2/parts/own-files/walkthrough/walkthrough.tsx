// Colonial Collections' own video walkthrough: picks the list of videos for the language, copied from version 1 of the datahub
// (colonial-heritage/colonial-collections, branch main) so that version 2
// looks the same. See v2/README.md, "Our own versions of parts".
import {getLocale} from 'next-intl/server';
import {parseWalkthrough} from './schema';
import WalkthroughTabs from './walkthrough-tabs';
import enVideos from './videos-en.json';
import nlVideos from './videos-nl.json';

const videosByLocale: Record<string, unknown> = {
  en: enVideos,
  nl: nlVideos,
};

function loadVideos(locale: string) {
  return parseWalkthrough(videosByLocale[locale] ?? videosByLocale.en, {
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
