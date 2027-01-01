# Crease Global for Android

Application ID `com.creaseglobal.cricket`. QA suffix `.qa`. No prior Android project was present in this tree. Confirm ownership and store availability before release.

Use JDK 17, Gradle 8.11.1, Android SDK 35, Build Tools 35.0.0 and a current Android System WebView. Source uses Android Gradle Plugin 8.9.2. The app requires API 26 or later. Android 13+ system back and older hardware back both route to WebView history. See the [Android command-line build guide](https://developer.android.com/build/building-cmdline) and [WebView origin checks](https://developer.android.com/privacy-and-security/risks/unsafe-uri-loading).

## Local QA only

From the repository root run `gradle -p Android :app:assembleDebug`. Use `python QA/preview.py` on the QA computer. Attach an authorized emulator or test device with the Android SDK's ADB tools. A debug key is local to each build environment. Use a clean test profile if changing QA signers.

```powershell
adb reverse tcp:18786 tcp:18786
adb install Android/app/build/outputs/apk/debug/app-debug.apk
```

The default debug app connects only to the computer's loopback fixture preview via this reverse mapping. The local transport exception is present only in debug resources. No public server or account is required for that preview. Do not use live credentials there. Remove the mapping after testing with `adb reverse --remove tcp:18786`. For an authorized HTTPS staging build supply the exact approved customer DNS name as `-PcreaseHost=$env:CREASE_CUSTOMER_HOST`. Do not supply a URL, path, private owner origin, port or secret. The website must serve the corresponding reviewed UI assets.

## Distribution gate

1. Confirm the customer domain, TLS chain, cookie behavior, account and subscription flows, supported WebView versions and redistribution rights on physical devices. Review identity, privacy, version code, API requirements and data safety disclosures. Use separate QA and publisher signing identities.
2. Build the unsigned candidate with `gradle -p Android :app:bundleRelease -PcreaseHost=$env:CREASE_CUSTOMER_HOST`. Release tasks fail without a host. Check the exact host in generated build configuration, inspect the merged manifest and confirm no debug cleartext overrides or QA artifacts.
3. Follow [Android's app signing guidance](https://developer.android.com/studio/publish/app-signing). Keep the publisher-controlled upload key outside the repository on a protected signing host. Use its interactive key provider or an approved secret manager. Do not put passwords in source, shell arguments or workflow logs. Sign the AAB with the upload key using jarsigner, verify the signer certificate fingerprint against the owner's record, then validate using bundletool. Verify standalone APK signatures using apksigner. Record version, Git SHA, signer fingerprint and SHA-256 of each final artifact.
4. Verify upgrade and rollback paths on a closed test track before proposing release. Never distribute a QA debug build as a publisher release. No signing key, production host or Play approval is included here.
