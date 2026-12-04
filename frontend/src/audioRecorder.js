
// ===================================
// 1. IMPORT VAD MODULE
// ===================================

import { createVAD } from "./vad.js";


// ===================================
// 2. DEFINE RECORDING CONFIGURATION
// ===================================

// Maximum time to wait for customer speech.

const MAX_WAIT_TIME = 20000;

// Maximum duration after speech begins.

const MAX_RECORD_TIME = 30000;


// ===================================
// 3. SELECT SUPPORTED AUDIO FORMAT
// ===================================

function getAudioFormat() {

    const formats = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
        "audio/ogg"
    ];

    return formats.find(
        type => MediaRecorder.isTypeSupported(type)
    );
}


// ===================================
// 4. AUTOMATIC AUDIO RECORDING
// ===================================

export function recordUntilSilence(
    stream,
    {
        signal,
        onStatus = () => {},
        onEnergy = () => {}
    } = {}
) {

    return new Promise((resolve, reject) => {

        let recorder = null;

        let vad = null;

        let waitTimer = null;

        let recordTimer = null;

        let speechDetected = false;

        let finished = false;

        const audioChunks = [];


        // -----------------------------------
        // CLEAN UP RECORDING RESOURCES
        // -----------------------------------

        function cleanup() {

            clearTimeout(waitTimer);

            clearTimeout(recordTimer);

            signal?.removeEventListener(
                "abort",
                cancelRecording
            );

            vad?.stop().catch(console.error);
        }


        // -----------------------------------
        // FINISH RECORDING
        // -----------------------------------

        function finishRecording(result, error) {

            if (finished) return;

            finished = true;

            cleanup();

            if (recorder) {

                recorder.onstop = null;

                if (recorder.state !== "inactive") {

                    recorder.stop();

                }
            }

            if (error) {

                reject(error);

            } else {

                resolve(result);

            }
        }


        // -----------------------------------
        // CANCEL RECORDING
        // -----------------------------------

        function cancelRecording() {

            finishRecording(
                null,
                new DOMException(
                    "Call ended",
                    "AbortError"
                )
            );
        }


        // -----------------------------------
        // STOP RECORDING
        // -----------------------------------

        function stopRecording() {

            cleanup();

            if (
                recorder &&
                recorder.state === "recording"
            ) {

                recorder.stop();

            }
        }


        // ===================================
        // 5. INITIALIZE RECORDER AND VAD
        // ===================================

        async function initialize() {

            try {

                if (signal?.aborted) {

                    cancelRecording();

                    return;
                }

                signal?.addEventListener(
                    "abort",
                    cancelRecording,
                    { once: true }
                );

                const mimeType = getAudioFormat();

                recorder = mimeType

                    ? new MediaRecorder(
                        stream,
                        { mimeType }
                    )

                    : new MediaRecorder(stream);


                // -----------------------------------
                // COLLECT AUDIO CHUNKS
                // -----------------------------------

                recorder.ondataavailable = event => {

                    if (event.data.size > 0) {

                        audioChunks.push(event.data);

                    }
                };


                // -----------------------------------
                // RETURN RECORDED AUDIO
                // -----------------------------------

                recorder.onstop = () => {

                    if (!speechDetected) {

                        finishRecording(null);

                        return;
                    }

                    const audioBlob = new Blob(
                        audioChunks,
                        {
                            type: recorder.mimeType ||
                                  mimeType ||
                                  "audio/webm"
                        }
                    );

                    finishRecording(
                        audioBlob.size > 0
                            ? audioBlob
                            : null
                    );
                };


                // -----------------------------------
                // HANDLE RECORDER ERRORS
                // -----------------------------------

                recorder.onerror = event => {

                    finishRecording(
                        null,
                        event.error ||
                        new Error("Recording failed")
                    );
                };


                // -----------------------------------
                // START RECORDING BEFORE VAD
                // -----------------------------------

                recorder.start();

                onStatus("Listening...");

                console.log("[RECORDER] Listening");


                // -----------------------------------
                // START VOICE ACTIVITY DETECTION
                // -----------------------------------

                const detector = await createVAD(
                    stream,
                    {
                        onEnergy,

                        onSpeechStart: () => {

                            speechDetected = true;

                            clearTimeout(waitTimer);

                            onStatus("Customer speaking...");

                            console.log(
                                "[RECORDER] Speech detected"
                            );

                            // Prevent unlimited recordings.

                            clearTimeout(recordTimer);

                            recordTimer = setTimeout(
                                stopRecording,
                                MAX_RECORD_TIME
                            );
                        },

                        onSpeechEnd: () => {

                            onStatus("Processing audio...");

                            console.log(
                                "[RECORDER] Speech ended"
                            );

                            stopRecording();
                        }
                    }
                );

                // Handle cancellation during initialization.

                if (finished) {

                    await detector.stop();

                    return;
                }

                vad = detector;


                // -----------------------------------
                // HANDLE CUSTOMER SILENCE
                // -----------------------------------

                if (!speechDetected) {

                    waitTimer = setTimeout(() => {

                        if (!speechDetected) {

                            console.log(
                                "[RECORDER] No speech detected"
                            );

                            finishRecording(null);

                        }

                    }, MAX_WAIT_TIME);

                }

            } catch (error) {

                finishRecording(null, error);

            }
        }

        initialize();

    });
}
