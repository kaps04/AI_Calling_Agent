// ===================================
// 1. IMPORT LIBRARIES
// ===================================

import { useState, useEffect, useRef } from "react";

import { recordUntilSilence } from "./audioRecorder.js";

import "./App.css";


// ===================================
// 2. DEFINE CONFIGURATION
// ===================================

const API_URL = "http://127.0.0.1:8000";

const GREETING =
    "Hello! I am your AI customer support assistant. " +
    "How can I help you today?";

const DEFAULT_ANALYTICS = {

    total_sessions: 0,
    active_sessions: 0,
    ended_sessions: 0,
    total_turns: 0,

    average_latency: 0,
    minimum_latency: 0,
    maximum_latency: 0,

    average_session_duration: 0,

    intent_distribution: []

};


// ===================================
// 3. DEFINE MAIN APPLICATION
// ===================================

function App() {

    // -----------------------------------
    // CONVERSATION STATE
    // -----------------------------------

    const [message, setMessage] = useState("");

    const [messages, setMessages] = useState([
        {
            role: "agent",
            text: GREETING
        }
    ]);

    const [sessionId, setSessionId] = useState(null);

    const [intent, setIntent] = useState("-");


    // -----------------------------------
    // LATENCY MONITORING
    // -----------------------------------

    const [latency, setLatency] = useState(0);

    const [sttLatency, setSttLatency] = useState(0);

    const [ttsLatency, setTtsLatency] = useState(0);


    // -----------------------------------
    // APPLICATION STATUS
    // -----------------------------------

    const [backendOnline, setBackendOnline] = useState(false);

    const [loading, setLoading] = useState(false);

    const [error, setError] = useState("");


    // -----------------------------------
    // VOICE CALL STATUS
    // -----------------------------------

    const [callActive, setCallActive] = useState(false);

    const [voiceStatus, setVoiceStatus] = useState("Ready");

    const [voiceEnabled, setVoiceEnabled] = useState(true);

    const [callDuration, setCallDuration] = useState(0);

    const [audioEnergy, setAudioEnergy] = useState(0);


    // -----------------------------------
    // BUSINESS ANALYTICS
    // -----------------------------------

    const [analytics, setAnalytics] = useState(
        DEFAULT_ANALYTICS
    );

    const [callHistory, setCallHistory] = useState([]);

    const [analyticsLoading, setAnalyticsLoading] =
        useState(false);

    const [analyticsError, setAnalyticsError] =
        useState("");

    const [lastUpdated, setLastUpdated] =
        useState(null);


    // -----------------------------------
    // HISTORICAL SESSION DETAILS
    // -----------------------------------

    const [selectedCall, setSelectedCall] =
        useState(null);

    const [historicalTurns, setHistoricalTurns] =
        useState([]);

    const [historyLoading, setHistoryLoading] =
        useState(false);

    const [historyError, setHistoryError] =
        useState("");


    // -----------------------------------
    // DASHBOARD NAVIGATION
    // -----------------------------------

    const [activeTab, setActiveTab] = useState("live");


    // ===================================
    // 4. DEFINE REFERENCES
    // ===================================

    const messagesEndRef = useRef(null);

    const sessionRef = useRef(null);

    const streamRef = useRef(null);

    const controllerRef = useRef(null);

    const busyRef = useRef(false);

    const callStartRef = useRef(null);

    const analyticsBusyRef = useRef(false);

    const historyRequestRef = useRef(0);


    // ===================================
    // 5. CHECK BACKEND CONNECTION
    // ===================================

    useEffect(() => {

        async function checkBackend() {

            try {

                const response = await fetch(
                    `${API_URL}/health`,
                    {
                        signal: AbortSignal.timeout(4000)
                    }
                );

                setBackendOnline(response.ok);

            } catch {

                setBackendOnline(false);

            }
        }

        checkBackend();

        const interval = setInterval(
            checkBackend,
            5000
        );

        return () => clearInterval(interval);

    }, []);


    // ===================================
    // 6. AUTOMATIC CONVERSATION SCROLLING
    // ===================================

    useEffect(() => {

        const container =
            messagesEndRef.current?.parentElement;

        if (container) {

            container.scrollTo({

                top: container.scrollHeight,

                behavior: "smooth"

            });

        }

    }, [messages, loading, activeTab]);


    // ===================================
    // 7. CALL DURATION MONITORING
    // ===================================

    useEffect(() => {

        if (!callActive) return;

        const interval = setInterval(() => {

            if (callStartRef.current !== null) {

                const elapsed = Math.floor(

                    (
                        performance.now() -
                        callStartRef.current
                    ) / 1000

                );

                setCallDuration(elapsed);

            }

        }, 1000);

        return () => clearInterval(interval);

    }, [callActive]);


    // ===================================
    // 8. FETCH ANALYTICS PERIODICALLY
    // ===================================

    useEffect(() => {

        if (!backendOnline) return;

        const controller = new AbortController();

        refreshDashboard(controller.signal);

        const interval = setInterval(() => {

            refreshDashboard(controller.signal);

        }, 5000);

        return () => {

            clearInterval(interval);

            controller.abort();

        };

    }, [backendOnline]);


    // ===================================
    // 9. CLEAN UP ON COMPONENT REMOVAL
    // ===================================

    useEffect(() => {

        return () => {

            controllerRef.current?.abort();

            streamRef.current?.getTracks().forEach(
                track => track.stop()
            );

        };

    }, []);


    // ===================================
    // 10. FORMAT DISPLAY VALUES
    // ===================================

    function formatDuration(seconds) {

        if (seconds === null || seconds === undefined) {

            return "-";

        }

        const totalSeconds = Math.max(
            0,
            Math.floor(Number(seconds) || 0)
        );

        const minutes = Math.floor(
            totalSeconds / 60
        );

        const remainingSeconds = totalSeconds % 60;

        return (

            String(minutes).padStart(2, "0") +

            ":" +

            String(remainingSeconds).padStart(2, "0")

        );
    }


    function formatLatency(value) {

        return (Number(value) || 0).toFixed(3);

    }


    function formatIntent(value) {

        if (!value) return "-";

        return value.replaceAll("_", " ");

    }


    function formatDate(value) {

        if (!value) return "-";

        // SQLite CURRENT_TIMESTAMP uses UTC.

        const normalized = value.includes("T")

            ? value

            : value.replace(" ", "T") + "Z";

        const date = new Date(normalized);

        if (Number.isNaN(date.getTime())) {

            return value;

        }

        return date.toLocaleString();
    }


    // ===================================
    // 11. CHECK API RESPONSE
    // ===================================

    async function checkResponse(response) {

        if (!response.ok) {

            const details = await response.text();

            throw new Error(

                `HTTP ${response.status}: ${details}`

            );

        }
    }


    // ===================================
    // 12. FETCH BUSINESS ANALYTICS
    // ===================================

    async function refreshDashboard(signal) {

        // Avoid overlapping polling requests.

        if (analyticsBusyRef.current) return;

        analyticsBusyRef.current = true;

        setAnalyticsLoading(true);

        try {

            const [analyticsResponse, historyResponse] =

                await Promise.all([

                    fetch(
                        `${API_URL}/analytics`,
                        { signal }
                    ),

                    fetch(
                        `${API_URL}/calls`,
                        { signal }
                    )

                ]);

            await checkResponse(analyticsResponse);

            await checkResponse(historyResponse);

            const analyticsData =
                await analyticsResponse.json();

            const historyData =
                await historyResponse.json();

            signal?.throwIfAborted();

            setAnalytics({

                ...DEFAULT_ANALYTICS,

                ...analyticsData

            });

            setCallHistory(

                Array.isArray(historyData)

                    ? historyData

                    : []

            );

            setLastUpdated(new Date());

            setAnalyticsError("");

        } catch (error) {

            if (error.name !== "AbortError") {

                setAnalyticsError(
                    "Unable to retrieve dashboard data."
                );

            }

        } finally {

            analyticsBusyRef.current = false;

            setAnalyticsLoading(false);

        }
    }


    // ===================================
    // 13. RETRIEVE HISTORICAL CALL
    // ===================================

    async function viewCallHistory(id) {

        const requestId = ++historyRequestRef.current;

        setHistoryLoading(true);

        setHistoryError("");

        setSelectedCall(null);

        setHistoricalTurns([]);

        try {

            const encodedId = encodeURIComponent(id);

            const [callResponse, transcriptResponse] =

                await Promise.all([

                    fetch(
                        `${API_URL}/calls/${encodedId}`
                    ),

                    fetch(
                        `${API_URL}/calls/${encodedId}/transcript`
                    )

                ]);

            await checkResponse(callResponse);

            await checkResponse(transcriptResponse);

            const callData =
                await callResponse.json();

            const transcriptData =
                await transcriptResponse.json();

            // Ignore outdated requests.

            if (
                requestId !== historyRequestRef.current
            ) return;

            setSelectedCall(callData);

            setHistoricalTurns(

                transcriptData.turns || []

            );

        } catch (error) {

            if (
                requestId === historyRequestRef.current
            ) {

                setHistoryError(error.message);

            }

        } finally {

            if (
                requestId === historyRequestRef.current
            ) {

                setHistoryLoading(false);

            }

        }
    }


    // ===================================
    // 14. CLOSE HISTORICAL SESSION DETAILS
    // ===================================

    function closeHistoryDetails() {

        historyRequestRef.current += 1;

        setSelectedCall(null);

        setHistoricalTurns([]);

        setHistoryLoading(false);

        setHistoryError("");

    }


    // ===================================
    // 15. END BACKEND SESSION
    // ===================================

    async function closeBackendSession(id) {

        if (!id) return true;

        try {

            const encodedId = encodeURIComponent(id);

            const response = await fetch(

                `${API_URL}/calls/${encodedId}/end`,

                {

                    method: "POST",

                    signal: AbortSignal.timeout(10000)

                }

            );

            await checkResponse(response);

            console.log("[CALL] Backend session closed");

            await refreshDashboard();

            return true;

        } catch {

            setError(

                "The local conversation ended, but " +

                "backend session cleanup could not be confirmed."

            );

            return false;

        }
    }


    // ===================================
    // 16. GENERATE AND PLAY AI SPEECH
    // ===================================

    async function speakResponse(text, signal) {

        signal?.throwIfAborted();

        setVoiceStatus("Generating speech...");

        const response = await fetch(

            `${API_URL}/synthesize`,

            {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify({ text }),

                signal

            }

        );

        await checkResponse(response);

        signal?.throwIfAborted();

        const measuredLatency = Number(

            response.headers.get("X-TTS-Latency")

        );

        setTtsLatency(

            Number.isFinite(measuredLatency)

                ? measuredLatency

                : 0

        );

        const audioBlob = await response.blob();

        signal?.throwIfAborted();

        const audioUrl = URL.createObjectURL(audioBlob);

        const audio = new Audio(audioUrl);

        setVoiceStatus("Speaking...");

        let cancelPlayback;

        try {

            await new Promise((resolve, reject) => {

                cancelPlayback = () => {

                    audio.pause();

                    reject(

                        new DOMException(

                            "Call ended",

                            "AbortError"

                        )

                    );

                };

                signal?.addEventListener(

                    "abort",

                    cancelPlayback,

                    { once: true }

                );

                audio.onended = resolve;

                audio.onerror = () => reject(

                    new Error("Audio playback failed")

                );

                if (signal?.aborted) {

                    cancelPlayback();

                    return;

                }

                audio.play().catch(reject);

            });

        } finally {

            signal?.removeEventListener(

                "abort",

                cancelPlayback

            );

            audio.pause();

            URL.revokeObjectURL(audioUrl);

        }
    }


    // ===================================
    // 17. PROCESS CUSTOMER MESSAGE
    // ===================================

    async function processMessage(

        customerMessage,

        source = "text",

        signal

    ) {

        signal?.throwIfAborted();

        if (!customerMessage.trim()) return null;

        // Create a client-side session ID before
        // sending the first request.

        if (!sessionRef.current) {

            sessionRef.current = crypto.randomUUID();

            setSessionId(sessionRef.current);

        }

        const currentSessionId = sessionRef.current;

        setMessages(previous => [

            ...previous,

            {

                role: "customer",

                text: customerMessage,

                source

            }

        ]);

        setVoiceStatus("Thinking...");

        // Do not abort a submitted business operation
        // halfway through processing. Wait for its result
        // before performing backend session cleanup.

        const response = await fetch(

            `${API_URL}/chat`,

            {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify({

                    message: customerMessage,

                    session_id: currentSessionId

                })

            }

        );

        await checkResponse(response);

        const result = await response.json();

        sessionRef.current = result.session_id;

        setSessionId(result.session_id);

        setIntent(result.intent);

        setLatency(result.latency);

        setMessages(previous => [

            ...previous,

            {

                role: "agent",

                text: result.response

            }

        ]);

        // Refresh persisted session metrics.

        refreshDashboard();

        signal?.throwIfAborted();

        // Voice calls always speak the response.

        if (source === "voice" || voiceEnabled) {

            await speakResponse(

                result.response,

                signal

            );

        }

        return result;
    }


    // ===================================
    // 18. TRANSCRIBE CUSTOMER AUDIO
    // ===================================

    async function transcribeRecording(

        audioBlob,

        signal

    ) {

        setVoiceStatus("Transcribing...");

        let extension = "webm";

        if (audioBlob.type.includes("mp4")) {

            extension = "mp4";

        } else if (audioBlob.type.includes("ogg")) {

            extension = "ogg";

        } else if (audioBlob.type.includes("wav")) {

            extension = "wav";

        }

        const formData = new FormData();

        formData.append(

            "file",

            audioBlob,

            `customer.${extension}`

        );

        const response = await fetch(

            `${API_URL}/transcribe`,

            {

                method: "POST",

                body: formData,

                signal

            }

        );

        await checkResponse(response);

        const result = await response.json();

        signal?.throwIfAborted();

        setSttLatency(result.latency);

        return result.text;
    }


    // ===================================
    // 19. RESET CONVERSATION
    // ===================================

    function resetConversation() {

        sessionRef.current = null;

        setSessionId(null);

        setIntent("-");

        setLatency(0);

        setSttLatency(0);

        setTtsLatency(0);

        setCallDuration(0);

        setAudioEnergy(0);

        setMessage("");

        setError("");

        setMessages([

            {

                role: "agent",

                text: GREETING

            }

        ]);

    }


    // ===================================
    // 20. START AUTOMATIC VOICE CALL
    // ===================================

    async function startCall() {

        if (

            busyRef.current ||

            !backendOnline

        ) return;

        busyRef.current = true;

        setLoading(true);

        // Close a previous text conversation before
        // starting a separate voice session.

        if (sessionRef.current) {

            const closed = await closeBackendSession(
                sessionRef.current
            );

            if (!closed) {

                busyRef.current = false;

                setLoading(false);

                return;

            }

        }

        resetConversation();

        setActiveTab("live");

        setCallActive(true);

        callStartRef.current = performance.now();

        const controller = new AbortController();

        controllerRef.current = controller;

        const signal = controller.signal;

        let stream = null;


        try {

            // -----------------------------------
            // REQUEST MICROPHONE ACCESS
            // -----------------------------------

            setVoiceStatus("Requesting microphone...");

            stream =

                await navigator.mediaDevices.getUserMedia({

                    audio: {

                        echoCancellation: true,

                        noiseSuppression: true,

                        autoGainControl: true

                    }

                });

            streamRef.current = stream;

            signal.throwIfAborted();


            // -----------------------------------
            // PLAY INITIAL GREETING
            // -----------------------------------

            stream.getAudioTracks().forEach(

                track => track.enabled = false

            );

            await speakResponse(

                GREETING,

                signal

            );


            // -----------------------------------
            // AUTOMATIC CONVERSATION LOOP
            // -----------------------------------

            while (!signal.aborted) {

                stream.getAudioTracks().forEach(

                    track => track.enabled = true

                );

                setLoading(false);

                const audioBlob =

                    await recordUntilSilence(

                        stream,

                        {

                            signal,

                            onStatus: setVoiceStatus,

                            onEnergy: setAudioEnergy

                        }

                    );

                signal.throwIfAborted();

                if (!audioBlob) continue;


                // Disable microphone while processing.

                stream.getAudioTracks().forEach(

                    track => track.enabled = false

                );

                setAudioEnergy(0);

                setLoading(true);


                // -----------------------------------
                // SPEECH-TO-TEXT
                // -----------------------------------

                const transcription =

                    await transcribeRecording(

                        audioBlob,

                        signal

                    );

                if (!transcription.trim()) continue;


                // -----------------------------------
                // PROCESS CUSTOMER MESSAGE
                // -----------------------------------

                const result = await processMessage(

                    transcription,

                    "voice",

                    signal

                );


                // -----------------------------------
                // AUTOMATIC CALL TERMINATION
                // -----------------------------------

                // The backend determines whether
                // the conversation should end.

                if (result?.end_call === true) {

                    setVoiceStatus("Ending call...");

                    break;

                }

                await new Promise(

                    resolve => setTimeout(resolve, 250)

                );

            }

        } catch (error) {

            if (error.name !== "AbortError") {

                console.error("[CALL ERROR]", error);

                setError(error.message);

            }

        } finally {

            // -----------------------------------
            // RELEASE LOCAL CALL RESOURCES
            // -----------------------------------

            controller.abort();

            stream?.getTracks().forEach(

                track => track.stop()

            );

            streamRef.current = null;

            controllerRef.current = null;

            if (callStartRef.current !== null) {

                setCallDuration(

                    Math.floor(

                        (

                            performance.now() -

                            callStartRef.current

                        ) / 1000

                    )

                );

            }

            callStartRef.current = null;

            setAudioEnergy(0);

            setVoiceStatus("Closing session...");


            // -----------------------------------
            // CLOSE BACKEND CALL SESSION
            // -----------------------------------

            const closed = await closeBackendSession(

                sessionRef.current

            );

            if (closed) {

                sessionRef.current = null;

            }

            busyRef.current = false;

            setCallActive(false);

            setLoading(false);

            setVoiceStatus(

                closed

                    ? "Call ended"

                    : "Call ended; cleanup unconfirmed"

            );

            console.log("[CALL] Conversation ended");

        }
    }


    // ===================================
    // 21. MANUALLY END VOICE CALL
    // ===================================

    function endCall() {

        setVoiceStatus("Ending call...");

        // Stop recording and playback immediately.

        controllerRef.current?.abort();

        streamRef.current?.getTracks().forEach(

            track => track.stop()

        );

        setAudioEnergy(0);

        // Backend cleanup is performed by the
        // finally block in startCall().

    }


    // ===================================
    // 22. HANDLE TEXT CONVERSATION
    // ===================================

    async function sendMessage(event) {

        event.preventDefault();

        const customerMessage = message.trim();

        if (

            !customerMessage ||

            busyRef.current ||

            callActive ||

            !backendOnline

        ) return;

        busyRef.current = true;

        setLoading(true);

        setMessage("");

        setError("");

        const controller = new AbortController();

        controllerRef.current = controller;

        let conversationEnded = false;

        try {

            const result = await processMessage(

                customerMessage,

                "text",

                controller.signal

            );

            if (result?.end_call === true) {

                conversationEnded =

                    await closeBackendSession(

                        sessionRef.current

                    );

                if (conversationEnded) {

                    sessionRef.current = null;

                }

            }

        } catch (error) {

            if (error.name !== "AbortError") {

                setError(error.message);

            }

        } finally {

            controllerRef.current = null;

            busyRef.current = false;

            setLoading(false);

            setVoiceStatus(

                conversationEnded

                    ? "Conversation ended"

                    : "Ready"

            );

        }
    }


    // ===================================
    // 23. START NEW TEXT CONVERSATION
    // ===================================

    async function newConversation() {

        if (busyRef.current) return;

        busyRef.current = true;

        setLoading(true);

        try {

            if (sessionRef.current) {

                const closed = await closeBackendSession(

                    sessionRef.current

                );

                if (!closed) return;

            }

            resetConversation();

            setVoiceStatus("Ready");

        } finally {

            busyRef.current = false;

            setLoading(false);

        }
    }


    // ===================================
    // 24. BUILD ANALYTICS PANEL
    // ===================================

    function renderAnalytics() {

        const distribution =
            analytics.intent_distribution || [];

        const totalTurns = Math.max(

            analytics.total_turns || 0,

            1

        );

        return (

            <section className="analytics-panel">

                <div className="panel-heading">

                    <div>

                        <h2>Business Analytics</h2>

                        <p>

                            Persistent session and API metrics

                        </p>

                    </div>

                    <button

                        className="dashboard-button"

                        onClick={() => refreshDashboard()}

                        disabled={analyticsLoading}

                    >

                        {analyticsLoading

                            ? "Refreshing..."

                            : "Refresh"}

                    </button>

                </div>

                {analyticsError && (

                    <p className="error">

                        {analyticsError}

                    </p>

                )}

                <div className="analytics-grid">

                    <div className="metric-card">

                        <p>Total Sessions</p>

                        <h2>{analytics.total_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Active Sessions</p>

                        <h2>{analytics.active_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Ended Sessions</p>

                        <h2>{analytics.ended_sessions}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Conversation Turns</p>

                        <h2>{analytics.total_turns}</h2>

                    </div>

                    <div className="metric-card">

                        <p>Average API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.average_latency

                            )} s

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Average Session Duration</p>

                        <h2>

                            {formatDuration(

                                analytics.average_session_duration

                            )}

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Minimum API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.minimum_latency

                            )} s

                        </h2>

                    </div>

                    <div className="metric-card">

                        <p>Maximum API Latency</p>

                        <h2>

                            {formatLatency(

                                analytics.maximum_latency

                            )} s

                        </h2>

                    </div>

                </div>


                {/* INTENT DISTRIBUTION */}

                <div className="distribution-panel">

                    <h3>Intent Distribution</h3>

                    {distribution.length === 0 && (

                        <p className="muted-text">

                            No conversation data available.

                        </p>

                    )}

                    {distribution.map(item => {

                        const percentage =

                            item.count / totalTurns * 100;

                        return (

                            <div

                                className="distribution-item"

                                key={item.intent}

                            >

                                <div className="distribution-label">

                                    <span>

                                        {formatIntent(item.intent)}

                                    </span>

                                    <span>

                                        {item.count} turns

                                        {" · "}

                                        {percentage.toFixed(1)}%

                                    </span>

                                </div>

                                <div className="distribution-track">

                                    <div

                                        className="distribution-fill"

                                        style={{

                                            width: `${Math.min(

                                                percentage,

                                                100

                                            )}%`

                                        }}

                                    />

                                </div>

                            </div>

                        );

                    })}

                </div>

                <p className="muted-text">

                    Last updated:{" "}

                    {lastUpdated

                        ? lastUpdated.toLocaleTimeString()

                        : "-"}

                </p>

            </section>

        );
    }


    // ===================================
    // 25. BUILD CALL HISTORY PANEL
    // ===================================

    function renderCallHistory() {

        return (

            <section className="history-panel">

                <div className="panel-heading">

                    <div>

                        <h2>Conversation History</h2>

                        <p>

                            Persistent session records

                        </p>

                    </div>

                    <button

                        className="dashboard-button"

                        onClick={() => refreshDashboard()}

                        disabled={analyticsLoading}

                    >

                        Refresh

                    </button>

                </div>

                {analyticsError && (

                    <p className="error">

                        {analyticsError}

                    </p>

                )}

                {callHistory.length === 0 ? (

                    <p className="empty-state">

                        No conversations have been recorded.

                        Start a new conversation.

                    </p>

                ) : (

                    <div className="history-table-wrapper">

                        <table className="history-table">

                            <thead>

                                <tr>

                                    <th>Session</th>

                                    <th>Started</th>

                                    <th>Status</th>

                                    <th>Duration</th>

                                    <th>Details</th>

                                </tr>

                            </thead>

                            <tbody>

                                {callHistory.map(call => (

                                    <tr key={call.session_id}>

                                        <td title={call.session_id}>

                                            {call.session_id.slice(0, 12)}

                                            ...

                                        </td>

                                        <td>

                                            {formatDate(call.started_at)}

                                        </td>

                                        <td>

                                            <span className={

                                                `session-badge ${call.status}`

                                            }>

                                                {call.status}

                                            </span>

                                        </td>

                                        <td>

                                            {formatDuration(

                                                call.duration_seconds

                                            )}

                                        </td>

                                        <td>

                                            <button

                                                className="dashboard-button"

                                                onClick={() =>

                                                    viewCallHistory(

                                                        call.session_id

                                                    )

                                                }

                                            >

                                                View

                                            </button>

                                        </td>

                                    </tr>

                                ))}

                            </tbody>

                        </table>

                    </div>

                )}


                {/* HISTORICAL SESSION DETAILS */}

                {historyLoading && (

                    <p className="muted-text">

                        Loading session details...

                    </p>

                )}

                {historyError && (

                    <p className="error">

                        {historyError}

                    </p>

                )}

                {selectedCall && (

                    <div className="history-details">

                        <div className="panel-heading">

                            <h3>Session Details</h3>

                            <button

                                className="dashboard-button"

                                onClick={closeHistoryDetails}

                            >

                                Close

                            </button>

                        </div>

                        <p className="session-identifier">

                            {selectedCall.session_id}

                        </p>

                        <div className="history-summary">

                            <h3>Automatic Summary</h3>

                            <p>

                                {selectedCall.summary ||

                                    "Summary available after the session ends."}

                            </p>

                        </div>

                        <h3>Recorded Conversation Events</h3>

                        <p className="muted-text">

                            Personal conversation content is

                            withheld in persistent storage.

                        </p>

                        {historicalTurns.map(turn => (

                            <div

                                className="historical-turn"

                                key={turn.turn_id}

                            >

                                <div className="distribution-label">

                                    <strong>

                                        {formatIntent(turn.intent)}

                                    </strong>

                                    <span>

                                        {formatLatency(turn.latency)} s

                                    </span>

                                </div>

                                <p>{turn.customer_message}</p>

                                <p>{turn.agent_response}</p>

                                <small>

                                    {formatDate(turn.created_at)}

                                </small>

                            </div>

                        ))}

                    </div>

                )}

            </section>

        );
    }


    // ===================================
    // 26. BUILD USER INTERFACE
    // ===================================

    return (

        <div className="dashboard">

            {/* HEADER */}

            <header className="header">

                <div>

                    <h1>AI Business Calling Agent</h1>

                    <p>

                        Intelligent Customer Support System

                    </p>

                </div>

                <span className={

                    backendOnline

                        ? "status online"

                        : "status offline"

                }>

                    {backendOnline

                        ? "Backend Online"

                        : "Backend Offline"}

                </span>

            </header>


            {/* NAVIGATION */}

            <nav className="dashboard-tabs">

                <button

                    className={activeTab === "live"

                        ? "tab-button selected"

                        : "tab-button"}

                    onClick={() => setActiveTab("live")}

                >

                    Live Conversation

                </button>

                <button

                    className={activeTab === "analytics"

                        ? "tab-button selected"

                        : "tab-button"}

                    onClick={() => {

                        setActiveTab("analytics");

                        refreshDashboard();

                    }}

                >

                    Analytics

                </button>

                <button

                    className={activeTab === "history"

                        ? "tab-button selected"

                        : "tab-button"}

                    onClick={() => {

                        setActiveTab("history");

                        refreshDashboard();

                    }}

                >

                    Call History

                </button>

            </nav>


            {/* LATENCY MONITORING */}

            <section className="metrics">

                <div className="metric-card">

                    <p>STT Latency</p>

                    <h2>{formatLatency(sttLatency)} s</h2>

                </div>

                <div className="metric-card">

                    <p>API Latency</p>

                    <h2>{formatLatency(latency)} s</h2>

                </div>

                <div className="metric-card">

                    <p>TTS Latency</p>

                    <h2>{formatLatency(ttsLatency)} s</h2>

                </div>

            </section>


            {/* LIVE SESSION INDICATOR */}

            {callActive && activeTab !== "live" && (

                <div className="active-call-banner">

                    <span>

                        Voice call active · {formatDuration(callDuration)}

                    </span>

                    <button

                        className="stop-recording"

                        onClick={endCall}

                    >

                        End Call

                    </button>

                </div>

            )}


            {/* LIVE CONVERSATION TAB */}

            {activeTab === "live" && (

                <>

                    <section className="voice-panel">

                        <div className={

                            callActive

                                ? "microphone-icon call-active"

                                : "microphone-icon"

                        }>

                            <svg

                                width="38"

                                height="38"

                                viewBox="0 0 24 24"

                                fill="none"

                                stroke="currentColor"

                                strokeWidth="1.8"

                                strokeLinecap="round"

                                strokeLinejoin="round"

                                aria-hidden="true"

                            >

                                <rect

                                    x="9"

                                    y="2"

                                    width="6"

                                    height="13"

                                    rx="3"

                                />

                                <path d="M5 10v2a7 7 0 0 0 14 0v-2" />

                                <path d="M12 19v3M8 22h8" />

                            </svg>

                        </div>

                        <h2>AI Customer Assistant</h2>

                        <div className="call-duration">

                            {formatDuration(callDuration)}

                        </div>

                        <p className="voice-status" role="status">

                            {voiceStatus}

                        </p>


                        {/* MICROPHONE ENERGY */}

                        <div className="energy-meter">

                            <div

                                className="energy-fill"

                                style={{

                                    width: `${Math.min(

                                        audioEnergy * 1000,

                                        100

                                    )}%`

                                }}

                            />

                        </div>


                        {/* DETECTED INTENT */}

                        <p className="detected-intent">

                            Detected Intent:{" "}

                            {formatIntent(intent)}

                        </p>


                        {/* VOICE CONTROLS */}

                        <div className="voice-controls">

                            <button

                                className="start-recording"

                                onClick={startCall}

                                disabled={

                                    callActive ||

                                    loading ||

                                    !backendOnline

                                }

                            >

                                Start Call

                            </button>

                            <button

                                className="stop-recording"

                                onClick={endCall}

                                disabled={!callActive}

                            >

                                End Call

                            </button>

                        </div>

                        <label className="voice-option">

                            <input

                                type="checkbox"

                                checked={voiceEnabled}

                                disabled={callActive || loading}

                                onChange={event =>

                                    setVoiceEnabled(

                                        event.target.checked

                                    )

                                }

                            />

                            Enable spoken responses for text chat

                        </label>

                    </section>


                    {/* LIVE CONVERSATION TRANSCRIPT */}

                    <section className="chat-container">

                        <div className="chat-header">

                            <h2>Live Conversation</h2>

                            <button

                                onClick={newConversation}

                                disabled={callActive || loading}

                            >

                                New Conversation

                            </button>

                        </div>

                        <div className="messages">

                            {messages.map((item, index) => (

                                <div

                                    key={index}

                                    className={`message ${item.role}`}

                                >

                                    <span className="message-role">

                                        {item.role === "agent"

                                            ? "AI Agent"

                                            : item.source === "voice"

                                                ? "Customer · Voice"

                                                : "Customer"}

                                    </span>

                                    <p>{item.text}</p>

                                </div>

                            ))}

                            {loading && (

                                <div className="message agent">

                                    {voiceStatus}

                                </div>

                            )}

                            <div ref={messagesEndRef} />

                        </div>


                        {/* ERROR DISPLAY */}

                        {error && (

                            <p className="error" role="alert">

                                {error}

                            </p>

                        )}


                        {/* TEXT INPUT */}

                        <form

                            className="input-container"

                            onSubmit={sendMessage}

                        >

                            <input

                                type="text"

                                placeholder="Enter your message..."

                                value={message}

                                onChange={event =>

                                    setMessage(event.target.value)

                                }

                                disabled={callActive || loading}

                            />

                            <button

                                type="submit"

                                disabled={

                                    callActive ||

                                    loading ||

                                    !backendOnline

                                }

                            >

                                Send

                            </button>

                        </form>

                    </section>

                </>

            )}


            {/* ANALYTICS TAB */}

            {activeTab === "analytics" &&

                renderAnalytics()}


            {/* HISTORY TAB */}

            {activeTab === "history" &&

                renderCallHistory()}


            {/* FOOTER */}

            <footer>

                Session: {sessionId || "Not started"}

                <p>

                    Qwen | LangGraph | FastAPI |

                    Whisper | Piper | SQLite

                </p>

            </footer>

        </div>

    );
}


// ===================================
// 27. EXPORT APPLICATION
// ===================================

export default App;