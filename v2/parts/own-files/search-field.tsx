'use client';

// Colonial Collections' own search field on the home page, copied from version 1 of the datahub
// (colonial-heritage/colonial-collections, branch main) so that version 2
// looks the same. See v2/README.md, "Our own versions of parts".
import {useListStore} from '@p-322/list-store';
import {MagnifyingGlassIcon} from '@heroicons/react/24/solid';
import {useRouter} from '@/navigation';
import {useTranslations} from 'next-intl';
import {useEffect, useState} from 'react';

export function SearchFieldHome() {
  const tHome = useTranslations('Home');
  const t = useTranslations('Filters');
  const router = useRouter();
  const query = useListStore(s => s.query);
  const queryChange = useListStore(s => s.queryChange);
  const [inputText, setInputText] = useState(query);
  const [isMounted, setIsMounted] = useState(false);

  // Wait for hydration to complete before enabling the input
  useEffect(() => {
    setIsMounted(true);
  }, []);

  useEffect(() => {
    setInputText(query);
  }, [query]);

  const search = () => {
    queryChange(inputText);
    if (inputText.length > 0) {
      const urlSearchParams = new URLSearchParams({query: inputText});
      router.replace(`/objects?${urlSearchParams}`);
    }
  };

  return (
    <div className="flex justify-between w-full" role="searchbox">
      <input
        data-testid="searchQuery"
        value={inputText}
        onChange={e => setInputText(e.target.value)}
        type="text"
        name="search"
        id="search"
        className="w-full rounded-l p-3 placeholder:text-blue-grey-500 placeholder:italic text-consortium-blue-800 not-italic"
        aria-label={t('accessibilityTypeToFilter')}
        placeholder={tHome('searchPlaceholder')}
        onKeyUp={e => {
          if (e.key === 'Enter') {
            search();
          }
        }}
        disabled={!isMounted}
      />
      <button
        disabled={!isMounted}
        className="rounded-r flex items-center p-3 bg-consortium-green-300"
        aria-label={t('accessibilityClickToSearch')}
        onClick={search}
      >
        <MagnifyingGlassIcon className="w-6 h-6 fill-consortium-blue-800" />
      </button>
    </div>
  );
}
