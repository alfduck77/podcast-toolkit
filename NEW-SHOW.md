# Starting a New Show

The [starter](starter) folder has every file a new show needs. The owner does two things on GitHub. An AI assistant does the rest.

To begin, give an AI assistant this request, with the blanks filled in:

```
Start a new podcast for me by following NEW-SHOW.md in https://github.com/alfduck77/podcast-toolkit

Name:
What it covers:
Voice (or "help me choose"):
Usual length in minutes:
Schedule (or "when I ask"):
```

## 1. Settle the details

Ask the owner for anything missing from the request. Agree on a short repository name with no spaces, such as `evening-report`. It becomes part of the feed's address, so it can't change later.

To help choose a voice, run [Hear a sample](https://github.com/alfduck77/podcast-toolkit/actions/workflows/sample.yml) with a sentence or two in the show's style. These voices are available:

- Men: am_adam, am_echo, am_eric, am_fenrir, am_liam, am_michael, am_onyx, am_puck, am_santa
- Women: af_alloy, af_aoede, af_bella, af_heart, af_jessica, af_kore, af_nicole, af_nova, af_river, af_sarah, af_sky

The Daily News Brief uses am_michael and W-E-Pod uses am_liam.

## 2. The owner's part

1. [Create a repository](https://github.com/new) with the agreed name. Choose **Public**, and turn on **Add README**.
2. In the new repository, open **Settings → Pages**. Under Build and deployment, set Source to **GitHub Actions**.
3. Make sure the AI assistant can open the new repository. If it can't, add the repository under [GitHub's app settings](https://github.com/settings/installations).

## 3. Set up the show

1. Copy everything in [starter](starter) to the top of the new repository, including the `.github` folder. Replace the README that's there.
2. Fill in every blank in [brackets] in `show.json` and `README.md`. Leave `online` set to false. [podcast/show.py](podcast/show.py) explains the optional settings, such as pauses.
3. Keep personal details about the owner out of every file. The repository is public.

## 4. Make a test episode

Write a real first episode and save it as the README describes. The show records it, but nothing goes online while `online` is false. Give the owner a link to the run so they can download the recording under Artifacts and listen.

Change the script, voice or pauses until the owner is happy. Saving a change records it again. Before going live, delete any test scripts that shouldn't be published.

## 5. Go live

1. When the owner says so, change `online` to true in `show.json`. In the same change, set `words_per_minute` to the pace shown by "Length check" in the last recording's log, so a cut-off episode is caught. Saving that publishes the episode. If more than one script is saved, that run stops to be safe. Go to Actions, then Publish, then Run workflow, and turn on the first-episode option.
2. Give the owner the feed address, `https://alfduck77.github.io/repository-name/feed.xml`, to paste into the search box of their podcast app.
3. Add the repository to [shows.json](shows.json) here, so changes to the toolkit are tested on it too.
4. If the show has a schedule, set up a scheduled task that says only to make today's episode by following the repository's README.
