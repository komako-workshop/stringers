# App privacy: what counts, what each SDK sends, and the file formats

Used by [../tools/privacy.md](../tools/privacy.md) and `../scripts/privacy-kit.py`. Everything here was read on the linked official page on **2026-12-23**. Pages change: open the ones you rely on again (step 1 of the tool) and trust the page over this file.

## Apple's pages

| What | Page |
|---|---|
| Label: what "collect", "linked" and "tracking" mean, all data types, all purposes | https://developer.apple.com/app-store/app-privacy-details/ (Chinese terms: `/cn/app-store/app-privacy-details/`) |
| Where to click in App Store Connect | https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy |
| Manifest: collected data | https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests |
| Manifest: required reason APIs and their codes | https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api |
| What a privacy policy must contain | App Review Guidelines 5.1.1(i), and 5.1.2(i) for sharing with third parties, "including with third-party AI" |

The documentation pages need JavaScript. With `curl`, read `https://developer.apple.com/tutorials/data/documentation/bundleresources/<page>.json` instead.

## Rules people get wrong

1. **Collected** means it leaves the device *and* someone (you or a vendor) can read it for longer than serving the request takes. On-device only, including a location used for a local calculation, is not collected. If you send something derived from it, judge that result on its own.
2. **A vendor keeping it counts.** A photo that passes through your server to an AI API is collected if the AI vendor keeps logs.
3. **Linked** is about what this app does, not the SDK's default. The manifests shipped by Sentry, PostHog and RevenueCat say "not linked"; once the code calls `setUser`, `identify` or `logIn` with an account id, the answer for that data is linked. PostHog says so itself: answer yes if you identify users, "even though the SDK's privacy manifest says no".
4. **Tracking** means joining this app's data with other companies' data for ads or ad measurement, or giving it to a data broker. Ordinary analytics, crash reports and subscriptions are not tracking. Ad and attribution SDKs usually are.
5. **Label and manifest cover different things.** The label covers the app plus every SDK. The app's own `PrivacyInfo.xcprivacy` does not need to repeat what linked SDKs collect. It does need every required reason API the app's own code uses, and each extension (widget, share sheet) is its own bundle with its own manifest.
6. **Payment details** typed into Apple's sheet, or a processor's page you never see, are not collected. Purchase history sent to RevenueCat, Superwall or Adapty is. StoreKit alone, with nothing sent to a server, is Apple's collection, not the app's.
7. **Free text** is Other User Content. When a field asks for a specific thing (name, email, weight), use that type. A support form that writes to a database is Customer Support.
8. **A push token** stored in a database identifies a device: Device ID. Asking only for local notifications collects nothing.
9. **"Data Not Collected" still needs a policy URL**, and a link to the policy inside the app.
10. **Optional disclosure** is narrow: every one of Apple's conditions has to hold. When unsure, disclose.

Required reason codes seen most: `UserDefaults` (also `@AppStorage`, AsyncStorage) `CA92.1`, or `1C8F.1` when shared through an app group; file creation or modification dates `C617.1` inside the app's container, `DDA9.1` when shown to the user; `SystemBootTime` `35F9.1`; `DiskSpace` `E174.1` or `85F4.1`. Read the text of a code on Apple's page before using it.

**Expo**: the manifest lives in `app.json` under `expo.ios.privacyManifests`, not in a loose file. Apple does not reliably read the manifests of static CocoaPods, so Expo (https://docs.expo.dev/guides/apple-privacy/) says to repeat the *required reasons* of its packages and other libraries there. Take them from `node_modules/<package>/ios/PrivacyInfo.xcprivacy`; when `node_modules` is not installed, use the vendor's page and say which packages you could not read.

## What the SDKs send

"Always" is what the vendor says must be declared for any use. The last column is what the *code* can add; look for it.

| SDK | Always | Added by how it is used | Official page |
|---|---|---|---|
| RevenueCat | Purchase History (App Functionality, Analytics); Coarse Location, country from IP | `logIn` / custom id → User ID, and purchases become linked; attributes → name, email | https://www.revenuecat.com/docs/platform-resources/apple-platform-resources/apple-app-privacy |
| Superwall | Purchase History (App Functionality, Analytics) | `identify` → linked | https://superwall.com/docs/ios/guides/app-privacy-nutrition-labels |
| Adapty | Purchase History, Product Interaction, Device ID | `customerUserId` → User ID, linked | https://adapty.io/docs/apple-app-privacy |
| PostHog | Product Interaction, Other Usage Data (Analytics); Coarse Location while GeoIP is on, the default | `identify` → User ID, linked; properties such as email → that type; error tracking → Crash Data | https://posthog.com/docs/session-replay/store-privacy-details |
| Google Analytics for Firebase | App instance id, screen views, sessions, purchases, general location from masked IP | `setUserID` → User ID, linked; Google signals or a linked Ads account → advertising and tracking questions | https://support.google.com/analytics/answer/10285841 |
| Firebase (Auth, Crashlytics, Messaging, …) | differs per product; read the section for each installed one | custom keys, user ids | https://firebase.google.com/docs/ios/app-store-data-collection |
| Amplitude | Product Interaction, Device ID, Coarse Location, all linked (its own manifest) | `setUserId` → User ID | https://github.com/amplitude/Amplitude-Swift/blob/main/Sources/Amplitude/PrivacyInfo.xcprivacy |
| Mixpanel | its manifest declares nothing, so declare from the events the code sends | `identify` → User ID, linked | https://github.com/mixpanel/mixpanel-swift |
| Sentry | Crash Data, Performance Data, Other Diagnostic Data (App Functionality) | `setUser` → User ID / email, linked; `sendDefaultPii` → more user data | https://docs.sentry.io/platforms/apple/data-management/apple-privacy-manifest/ and `…/data-management/data-collected/` |
| Google Mobile Ads | IP-based Coarse Location, crash logs, performance, Device ID, Advertising Data, Product Interaction | personalised ads → tracking | https://developers.google.com/admob/ios/privacy/data-disclosure |
| Meta SDK | Device ID (linked, tracking), Crash Data, Other Data (its own manifest) | logged events | https://github.com/facebook/facebook-ios-sdk/blob/main/FBSDKCoreKit/FBSDKCoreKit/PrivacyInfo.xcprivacy |
| Adjust | Device ID (linked, tracking), Product Interaction (its own manifest) | – | https://github.com/adjust/ios_sdk/blob/master/Adjust/PrivacyInfo.xcprivacy |
| OneSignal | push token, IP address, device data | `login`, email, SMS, location | https://documentation.onesignal.com/docs/en/data-collected-by-the-onesignal-sdk |
| Supabase, your own server | nothing by itself: whatever the code writes to it | every table column, upload and auth method | the project's own schema and functions |

AI APIs, for "how long do they keep it": OpenAI keeps abuse-monitoring logs up to 30 days by default (https://developers.openai.com/api/docs/guides/your-data). Anthropic deletes API inputs and outputs within 30 days, with exceptions (https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data). Gemini API: on the unpaid tier Google may use the content to improve its products and people may review it; paid use is logged for a limited time (https://ai.google.dev/gemini-api/terms). An SDK that is not in this table: find its vendor's App Store privacy page, or its `PrivacyInfo.xcprivacy`, and cite that.

## Inventory format

One JSON file drives the check, both pages and the manifest. Keep it outside the project (`/tmp/privacy-<app>.json`). `type` and `purposes` are Apple's manifest names without the prefix: `EmailAddress`, `PhotosorVideos`, `ProductInteraction`; `AppFunctionality`, `Analytics`, `ProductPersonalization`, `DeveloperAdvertising`, `ThirdPartyAdvertising`, `Other`.

```json
{"app": "Name",
 "items": [{"type": "CrashData", "what": "one plain phrase in the user's language", "to": ["Sentry"], "purposes": ["AppFunctionality"],
            "linked": true, "tracking": false, "own_code": false, "evidence": ["src/lib/telemetry.ts:14"], "source": "https://vendor page"}],
 "local":   [{"what": "stays on the device, or goes nowhere that keeps it, and why", "evidence": ["file:line"]}],
 "skipped": [{"what": "a place the scan listed that sends nothing about the user, and why", "evidence": ["file:line"]}],
 "apis": {"UserDefaults": ["CA92.1"]},
 "tracking_domains": [],
 "policy": {"zh": {"title": "", "updated": "更新日期：2026-12-23", "sections": [{"h": "heading", "p": ["paragraph", ["list item", "list item"]]}]}, "en": {}}}
```

One row per Apple type: merge several sources into one row with all receivers, purposes and lines. `own_code` is true when the app's own code sends it — whether to its own backend, an API it calls, or explicitly passed by app code into a third-party SDK (e.g. analytics/telemetry events); such rows go into the app's manifest. `source` is required for rows that exist because of an SDK. `policy` is added in round two; its first language is the page's default, and `updated` is printed as it is.
