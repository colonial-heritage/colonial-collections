// Colonial Collections' own video walkthrough: what one video in the list must hold, copied from version 1 of the datahub
// (colonial-heritage/colonial-collections, branch main) so that version 2
// looks the same. See v2/README.md, "Our own versions of parts".
import {z} from 'zod';

const VideoSchema = z.object({
  title: z.string().min(1),
  active: z.boolean().default(true),
  text: z.string().default(''),
  vimeoId: z.string().regex(/^\d+$/),
  vimeoHash: z.string().optional(),
});

const WalkthroughSchema = z.object({
  videos: z.array(z.unknown()).default([]),
});

export type Video = z.infer<typeof VideoSchema>;

// The videos of a list that are filled in correctly and not switched off. A
// video that is not filled in correctly is left out and reported, so that one
// mistake does not take the whole walkthrough off the page.
export function parseWalkthrough(
  list: unknown,
  {onInvalid}: {onInvalid?: (index: number, issues: unknown) => void} = {}
): Video[] {
  const parsed = WalkthroughSchema.safeParse(list);
  if (!parsed.success) {
    onInvalid?.(-1, parsed.error.issues);
    return [];
  }

  return parsed.data.videos.flatMap((entry, index) => {
    const result = VideoSchema.safeParse(entry);
    if (!result.success) {
      onInvalid?.(index, result.error.issues);
      return [];
    }
    if (!result.data.active) return [];
    return [result.data];
  });
}
