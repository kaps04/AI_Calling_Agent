
// ===================================
// 1. DEFINE VAD CONFIGURATION
// ===================================

// Minimum audio energy required to
// detect possible customer speech.

export const ENERGY_THRESHOLD = 0.015;

// Minimum continuous speech duration.

export const MIN_SPEECH_DURATION = 150;

// Minimum silence duration required
// to detect the end of speech.

export const SILENCE_DURATION = 1200;

// Audio analysis interval in milliseconds.

export const CHECK_INTERVAL = 30;


// ===================================
// 2. CALCULATE AUDIO ENERGY
// ===================================

export function calculateEnergy(audioData) {

    let sum = 0;

    // Calculate the sum of squared samples.

    for (let i = 0; i < audioData.length; i++) {

        sum += audioData[i] ** 2;

    }

    // Calculate Root Mean Square energy.

    const energy = Math.sqrt(
        sum / audioData.length
    );

    return energy;
}


// ===================================
// 3. DETECT SPEECH
// ===================================

export function isSpeech(
    audioData,
    threshold = ENERGY_THRESHOLD
) {

    const energy = calculateEnergy(audioData);

    return energy >= threshold;
}


// ===================================
// 4. CREATE VOICE ACTIVITY DETECTOR
// ===================================

export async function createVAD(

    stream,

    {
        onSpeechStart = () => {},
        onSpeechEnd = () => {},
        onEnergy = () => {},

        threshold = ENERGY_THRESHOLD

    } = {}

) {

    // -----------------------------------
    // 4.1. CREATE AUDIO CONTEXT
    // -----------------------------------

    const audioContext = new AudioContext();

    try {

        await audioContext.resume();

    } catch (error) {

        await audioContext.close();

        throw error;

    }


    // -----------------------------------
    // 4.2. CONNECT MICROPHONE
    // -----------------------------------

    // Convert microphone stream into
    // a Web Audio source node.

    const source =
        audioContext.createMediaStreamSource(
            stream
        );


    // -----------------------------------
    // 4.3. CREATE AUDIO ANALYSER
    // -----------------------------------

    const analyser =
        audioContext.createAnalyser();

    analyser.fftSize = 1024;

    // Connect microphone to the analyser.

    source.connect(analyser);


    // -----------------------------------
    // 4.4. CREATE AUDIO BUFFER
    // -----------------------------------

    const audioData = new Float32Array(
        analyser.fftSize
    );


    // -----------------------------------
    // 4.5. DEFINE SPEECH STATE
    // -----------------------------------

    let speechStarted = false;

    let speechStartTime = null;

    let silenceStartTime = null;

    let running = true;


    // ===================================
    // 5. ANALYSE MICROPHONE AUDIO
    // ===================================

    function analyseAudio() {

        if (!running) return;

        // Read current microphone samples.

        analyser.getFloatTimeDomainData(
            audioData
        );

        // Calculate audio energy.

        const energy = calculateEnergy(
            audioData
        );

        // Provide energy for monitoring
        // and future voice visualization.

        onEnergy(energy);

        // Determine whether sound exceeds
        // the speech detection threshold.

        const speaking = energy >= threshold;

        // Record current timestamp.

        const now = performance.now();


        // -----------------------------------
        // 5.1. WAIT FOR SPEECH
        // -----------------------------------

        if (!speechStarted) {

            if (speaking) {

                // Record when speech first appears.

                if (speechStartTime === null) {

                    speechStartTime = now;

                }

                // Calculate continuous speech duration.

                const speechDuration =
                    now - speechStartTime;

                // Confirm speech only after the
                // minimum duration has been reached.

                if (
                    speechDuration >=
                    MIN_SPEECH_DURATION
                ) {

                    speechStarted = true;

                    silenceStartTime = null;

                    speechStartTime = null;

                    console.log(
                        "[VAD] Speech detected"
                    );

                    onSpeechStart();

                }

            } else {

                // Reset if sound disappears before
                // the minimum speech duration.

                speechStartTime = null;

            }

            return;
        }


        // -----------------------------------
        // 5.2. MONITOR ACTIVE SPEECH
        // -----------------------------------

        if (speaking) {

            // Customer is still speaking.

            silenceStartTime = null;

        } else {

            // Record when silence begins.

            if (silenceStartTime === null) {

                silenceStartTime = now;

            }

            const silenceDuration =
                now - silenceStartTime;


            // -----------------------------------
            // 5.3. DETECT END OF SPEECH
            // -----------------------------------

            if (
                silenceDuration >=
                SILENCE_DURATION
            ) {

                speechStarted = false;

                speechStartTime = null;

                silenceStartTime = null;

                console.log(
                    "[VAD] End of speech detected"
                );

                onSpeechEnd();

            }
        }
    }


    // ===================================
    // 6. START CONTINUOUS AUDIO ANALYSIS
    // ===================================

    const interval = setInterval(
        analyseAudio,
        CHECK_INTERVAL
    );

    console.log("[VAD] Listening started");


    // ===================================
    // 7. STOP VOICE ACTIVITY DETECTION
    // ===================================

    async function stop() {

        if (!running) return;

        running = false;

        // Stop continuous audio analysis.

        clearInterval(interval);

        // Disconnect Web Audio components.

        source.disconnect();

        analyser.disconnect();

        // Release AudioContext resources.

        await audioContext.close();

        console.log("[VAD] Listening stopped");

    }


    // ===================================
    // 8. RETURN VAD CONTROLS
    // ===================================

    return {

        stop,

        isSpeaking: () => speechStarted

    };
}
