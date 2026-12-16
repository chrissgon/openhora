# Instagram

What Instagram is as a medium, for a professional account (Business or Creator) that publishes through the platform's API. A skill reads this file at the step that says "read the reference of the platform"; a script reads the same facts from `instagram.json`, beside this file. What belongs to the tool that publishes (tokens and how long they last, permissions, the service's endpoints, its container states and errors) is in the provider, not here.

Every fact carries the tag of its source in square brackets; the sources, with their addresses and the date each was read, are at the end. `not checked` marks a value the pages read do not state, or one that was not read. "The maintainer's choice" marks a value the maintainer decided because the platform states none. Dates are 2026-10-13, except the section "A profile" and its sources, read 2026-11-24, and the image facts of the section "Format: static" and the pattern of a post's address, read 2026-12-09.

## Post shape

- Shape: `video_with_caption`.
- Formats accepted: `reel`, `carousel`, `static`.
- Produced and published through the API: `reel`.
- Produced and published by hand: `static`. Its image is one made by the workbench's design work or a photo; while no publisher posts an image, the person posts it.
- Described, not yet produced or published: `carousel`. Nothing makes the images of a carousel yet.
- A vertical video is a `reel` here. The name `video` is not an Instagram format.
- The format is the value of the post file's `- Format:` line.

## Format: reel

- Needs: one vertical video and a caption. Whether the platform requires a caption: not stated [IG-media]; the workbench always writes one.
- Aspect: 9:16. The platform accepts ratios between 0.01:1 and 10:1 and recommends 9:16 so that nothing is cropped and no blank space is added [IG-media].
- Duration: at least 3 seconds, at most 15 minutes (900 seconds) [IG-media].
- Media type: a reel is made with the `media_type` value `REELS`; the values the page accepts are `CAROUSEL`, `REELS` and `STORIES` [IG-media].
- Caption: at most 2,200 characters, 30 hashtags and 20 @ mentions [IG-media]. How a character is counted: not stated.
- Container: MP4 or MOV, with no edit lists and the index (the moov atom) at the front of the file [IG-media].
- Video: H.264 or HEVC, progressive scan, closed GOP, 4:2:0 chroma, 23 to 60 frames per second, at most 1920 pixels wide (a minimum width: not stated), variable bit rate of at most 25 Mbps [IG-media].
- Audio: AAC, mono or stereo, at most 48 kHz, 128 kbps [IG-media].
- File size: at most 300 MB [IG-media]. The data file stores 300,000,000 bytes, reading MB as 10^6 bytes, the stricter reading; the page does not say which.
- Cover: by default the first frame. A cover frame is chosen by an offset in milliseconds into the video (`thumb_offset`, its maximum: not stated), or by a JPEG image of at most 8 MB in the sRGB colour space, ideally 9:16; an image of another ratio is cropped to its middle 9:16 rectangle. If both are given, the image wins [IG-media].
- Feed: a reel can appear in the Feed tab as well as the Reels tab (`share_to_feed`). Setting it does not guarantee placement. The platform's default: not stated [IG-media]. The maintainer's choice (2026-10-13): `true`. It is the default in the data file, with the decision recorded beside it (`decided_by`, `decided_on`).

## Format: carousel

- Needs: a sequence of images, videos or a mix, and one caption. Not produced yet.
- Aspect: not checked.
- Items: at most 10 [IG-publishing, IG-media]; the minimum: not stated [IG-media]. A reel cannot be an item [IG-media].
- Images: JPEG is the only format; MPO and JPS are not supported [IG-publishing]. Size and aspect of an image: not checked.
- Caption: on the carousel as a whole, at most 2,200 characters, 30 hashtags and 20 @ mentions; the caption of an item is not supported [IG-media].
- Posts per 24 hours: the page that describes carousels states 50 published posts per account in 24 hours, where its rate limit section states 100, and it does not reconcile the two [IG-publishing].

## Format: static

- Needs: one image and a caption. Produced, and published by hand while no publisher posts an image.
- Aspect: between 4:5 and 1.91:1 for an image posted through the API [IG-image-spec]. The help centre states a range of 1.91:1 to 3:4 for a photo shared in the app, and crops a photo outside it to a supported ratio [IG-photo]. The two pages differ on the tallest ratio and do not reconcile it; 4:5 is inside both.
- Image: JPEG is the only format; MPO and JPS are not supported [IG-publishing, IG-image-spec]. A file is told by its first bytes, not by its name.
- File size: at most 8 MB [IG-image-spec]. The data file stores 8,000,000 bytes, reading MB as 10^6 bytes, the stricter reading; the page does not say which.
- Width through the API: at least 320 pixels and at most 1440; a narrower image is scaled up and a wider one scaled down. The height follows from the width and the ratio [IG-image-spec].
- Width in the app: a photo is shared at most 1080 pixels wide. A photo between 320 and 1080 pixels wide keeps its resolution when its ratio is in the supported range; a narrower one is enlarged to 320 pixels and a wider one reduced to 1080. At 1080 pixels wide the height is between 566 and 1440 pixels [IG-photo].
- Size of a post image: 1080 x 1350 pixels (4:5). The platform names no single size: this is the width the app shares a photo at [IG-photo] with the tallest ratio both pages accept [IG-image-spec, IG-photo], so the image is neither cropped nor scaled on either path.
- Colour space: sRGB; an image in another colour space is converted to sRGB [IG-image-spec].
- Safe areas of the platform's own screens (how the profile grid or the feed crops a post image): not checked. Third-party pages describe a crop of the profile grid; no platform page read states one.
- Caption: at most 2,200 characters, 30 hashtags and 20 @ mentions, as stated for a media container in general [IG-media].

## A post

- A post is published by an account that is a professional account, for a business or a creator [IG-overview].
- Access: an app that serves only accounts it owns or manages needs the default (Standard) access. An app that serves accounts it does not own or manage needs Advanced access, which requires app review and business verification [IG-overview].
- Hosting: the video must be hosted on a publicly accessible server at the time of the attempt, whatever the login used [IG-publishing, IG-media]. The one exception is a resumable upload of a local file, offered only to apps that implemented Facebook Login for Business [IG-publishing].
- Scheduling: the pages read state no scheduling parameter, and tell an app that lets people schedule posts to enforce the posting limit itself [IG-publishing]. A third-party page claims one; that claim was not confirmed on a platform page. A post that must go out at a time is published at that time by a scheduled job.
- Posts per 24 hours through the API: the rate limit section states 100 published posts in a moving 24-hour period; the carousel section of the same page states 50, and the page does not explain the difference [IG-publishing]. The live figure for an account is read from the platform's `content_publishing_limit` endpoint [IG-publishing]; a plan never picks 100 or 50.
- A container made for a post expires after 24 hours [IG-media].

## Links, hashtags and mentions

- Hashtags: at most 30 in a caption. Mentions: at most 20 @ tags [IG-media].
- Whether a link in a caption is clickable: not checked.
- Whether a hashtag or a mention written in a caption becomes a link once published: not stated [IG-media].
- A first comment as a way to carry a link: not checked. The data file holds no first-comment limit.

## A profile

- Pieces: name (`name`), username (`username`), bio (`bio`), links (`links`), photo (`photo`), pinned posts (`pinned`), story highlights (`highlights`) and the category label of a professional account (`category`).
- Bio: at most 150 characters [IG-bio]. How a character is counted: not stated.
- Name: a limit is not stated on the pages read: `not checked`. The 30 characters that circulate are not on them.
- Search: the platform matches what a person types with usernames, bios, captions, hashtags and places, matches results by text, and advises a username or profile name related to the content of the posts [IG-search].
- Username: length and characters: `not checked`. A change on an account that reaches a lot of people may need to be reviewed [IG-edit].
- Links: up to 5 websites [IG-links].
- Pinned posts: up to 3 [IG-pin].
- Highlights: no number stated; a story added to highlights stays visible as a highlight until it is removed [IG-highlights].
- Photo: a size is not stated: `not checked`.
- Export: a person exports their own information from the "Your information and permissions" section of Accounts Center, with "Export your information" [IG-export]. Never scrape the platform.

## Comments and replies

- Not checked. Comments on this platform are out of scope of the data file: it has no reply, comment or identifier keys, and no parser reads this platform's comment links.

## The address of a post

- The host is `www.instagram.com`, compared exactly [IG-oembed].
- The platform's embed page shows a post's address as `https://www.instagram.com/p/<shortcode>/` and lists the reel shape as `https://www.instagram.com/reel/<media-shortcode>/` [IG-oembed]. A shortcode is not the identifier the API returns for a published post: the address a publisher prints comes from the platform's answer, and the data file holds no template for it (`post.url.template` is null).
- The data file's `post.url` accepts an address whose scheme is `https`, whose host is `www.instagram.com` and whose path is `/p/<shortcode>/` or `/reel/<shortcode>/`, the trailing slash optional: the page shows the address with and without it [IG-oembed]. Which characters a shortcode holds: not stated, so the pattern takes any one path segment. A query or a fragment: the page's shapes carry none, and the data file refuses them.
- The permanent address of a published post is a field of the media the API returns, described as "Permanent URL to the media" [IG-media-node]; an example value was not shown on that page.

## What can be read from outside

- Not checked: what a professional account can read of its own numbers or comments through the API, and what a person can see only on their own pages.

## What a fetch of a public post showed

A live run on 2026-12-14 of the fetcher, with no account and no cookie, on 5 public post links (all of the form `/p/<shortcode>/`, vertical 1080 by 1920 videos of 177 to 179 s): the `meta` stage ended ok on 5 of 5, the `video` stage ended ok on 5 of 5, and `measure` ended ok on 5 of 5. No login was asked for and no rate limit was met.

- The extractor needs the platform's web host for the post (the details and the page), plus a video CDN whose name changes with the data centre (`instagram.<site>.fna.fbcdn.net`). The `meta` stage reached only the web host (3 tunnels, 0 refused). The first `video` run with the web host alone ended `network` (6 tunnels refused, all to one CDN name), so the one suffix `.fna.fbcdn.net` was added; with it, 0 refused on 5 of 5.
- The posts carried no subtitle track (`subtitles: none` on 5 of 5), and the extractor has no subtitle code: `subtitles` stays null, and speech facts (words, beats) are null.
- The `meta` stage gives no duration for a post (null on 5 of 5); the file's own length is read after the download, which is why a `video` fetch is still bounded.
- The extractor's own address pattern takes any non-empty shortcode and treats a shortcode longer than 28 characters beyond the base as a private post; the fetch file bounds a shortcode at 5 to 39 characters and accepts `/p/` and `/reel/`, with or without the trailing slash. A `/tv/` link, a story, a profile and the `instagr.am` short link are refused by the pattern and the host list. Not verified: a `/reel/` link live (all 5 links were `/p/`), a private or age-gated post, and a post with a carousel of several videos.

## Sources

- [IG-publishing] Instagram Platform, Content Publishing: https://developers.facebook.com/docs/instagram-platform/content-publishing (read 2026-10-13)
- [IG-overview] Instagram Platform, Overview: https://developers.facebook.com/docs/instagram-platform/overview (read 2026-10-13)
- [IG-media] IG User Media reference: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media (read 2026-10-13)
- [IG-media-node] IG Media reference: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media (read 2026-10-13)
- [IG-oembed] Instagram oEmbed: https://developers.facebook.com/docs/instagram-platform/oembed (read 2026-10-13), and again for the pattern of a post's address (read 2026-12-09)
- [IG-bio] Add a bio to your Instagram profile: https://help.instagram.com/728994388226960/ (read 2026-11-24)
- [IG-search] Breaking Down How Instagram Search Works: https://about.instagram.com/blog/announcements/break-down-how-instagram-search-works (read 2026-11-24)
- [IG-edit] How to change your Instagram profile information: https://help.instagram.com/583107688369069/ (read 2026-11-24)
- [IG-links] Add a website to your Instagram profile: https://help.instagram.com/362497417173378/ (read 2026-11-24)
- [IG-pin] Pin a post to the top of your profile on Instagram: https://help.instagram.com/318456537074409/ (read 2026-11-24)
- [IG-highlights] Add a story to your Story Highlights: https://help.instagram.com/813938898787367/ (read 2026-11-24)
- [IG-export] Review and export a copy of your Instagram information: https://help.instagram.com/181231772500920/ (read 2026-11-24)
- [IG-image-spec] IG User Media reference, its image specifications: https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media (read 2026-12-09)
- [IG-photo] Image resolution of photos you share on Instagram, Instagram Help Center: https://www.facebook.com/help/instagram/1631821640426723 (read 2026-12-09)
