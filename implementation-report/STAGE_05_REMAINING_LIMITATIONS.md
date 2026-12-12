# STAGE 05 — REMAINING LIMITATIONS

1. **Manual Local Invitation Delivery:** Invitations are issued by the local administrator (`POST /api/v1/auth/admin/invitations`) and delivered out-of-band on the local machine; automated email/SMS/external identity federation is not implemented in Stage 05.
2. **Live External Online Provider Calls Unexecuted:** Gemini Free, Groq Free, and OpenRouter Free adapters (`CloudConsent`, `CloudContextPayload`, request builders, response parsers, 429 cooldowns) are verified via controlled unit/mocked-transport tests; live external HTTP calls were not executed because no user API keys are configured.
3. **RAM-Gated Execution of 1.5B Models Under Host Load:** `qwen2.5-1.5b-instruct` (`>= 4.92 GiB`) and `Qwen2.5-Coder-1.5B` (`>= 4.41 GiB`, `EXPERIMENTAL`) execute live when host free RAM meets their thresholds (verified live in `stage05_closure_patch_tests.log`), and are safely gated (`WAITING_FOR_RESOURCE`) when background host load reduces free RAM below those floors.
4. **Process-Local `ResourceGuard` Locking:** Single backend application process supported; multi-process model server launches are out of scope.
5. **Localhost Threat Model:** Stage 05 API binds to localhost/Tauri origins; TLS/mTLS for remote access is deferred to Stage 07.
6. **Deferred to Stage 06+:** Voice (VAD/STT/TTS), Live Vision (YuNet/MediaPipe/SFace), Biometric Vault integration, PC/browser automation, and Tauri Command Centre UI.
