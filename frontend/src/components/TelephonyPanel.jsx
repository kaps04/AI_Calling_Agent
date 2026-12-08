// ===================================
// 1. IMPORT LIBRARIES
// ===================================

import { useState, useEffect, useRef } from "react";


// ===================================
// 2. API CONFIGURATION
// ===================================

const API_URL = "http://127.0.0.1:8000";


// ===================================
// 3. TELEPHONY DASHBOARD
// ===================================

export default function TelephonyPanel() {

    const [telephony, setTelephony] = useState(null);

    const [confirmed, setConfirmed] = useState(false);

    const [loading, setLoading] = useState(false);

    const [message, setMessage] = useState("");

    const [error, setError] = useState("");

    const monitoringRef = useRef(false);


    // ===================================
    // 4. REFRESH TELEPHONE STATUS
    // ===================================

    async function refreshStatus() {

        if (monitoringRef.current) return;

        monitoringRef.current = true;

        try {

            const response = await fetch(

                `${API_URL}/telephony/status`,

                {
                    signal: AbortSignal.timeout(15000)
                }
            );

            if (!response.ok) {

                throw new Error(
                    "Telephony status unavailable."
                );
            }

            const data = await response.json();

            setTelephony(data);

        } catch {

            setTelephony(null);

        } finally {

            monitoringRef.current = false;
        }
    }


    // ===================================
    // 5. AUTOMATIC MONITORING
    // ===================================

    useEffect(() => {

        refreshStatus();

        const timer = setInterval(
            refreshStatus,
            5000
        );

        return () => clearInterval(timer);

    }, []);


    // ===================================
    // 6. COMPUTE CALL AVAILABILITY
    // ===================================

    const online = telephony?.online === true;

    const registered =

        telephony?.registered_extensions?.includes(
            "1001"
        ) ?? false;

    const activeCalls =

        telephony?.active_calls ?? null;

    const canCall =

        online &&

        registered &&

        activeCalls === 0 &&

        confirmed &&

        !loading;


    // ===================================
    // 7. INITIATE OUTBOUND CALL
    // ===================================

    async function makeCall() {

        if (!canCall) return;

        setLoading(true);

        setMessage("");

        setError("");

        setConfirmed(false);

        try {

            const response = await fetch(

                `${API_URL}/telephony/outbound`,

                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        extension: "1001",
                        confirmed: true
                    }),

                    signal: AbortSignal.timeout(60000)
                }
            );

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    data.detail || "Call request failed."
                );
            }

            setMessage(
                "Call request submitted. Check Linphone."
            );

        } catch (err) {

            setError(

                err.name === "TimeoutError"

                    ? "Call outcome unknown. Check Linphone before retrying."

                    : err.message
            );

        } finally {

            setLoading(false);

            await refreshStatus();
        }
    }


    // ===================================
    // 8. RENDER DASHBOARD
    // ===================================

    return (

        <section className="telephony-panel">

            <h2>Telephony Management</h2>

            <p>
                SIP connectivity and AI outbound calling.
            </p>

            <div className="telephony-metrics">

                <div className="metric-card">

                    <p>Asterisk Server</p>

                    <h2>
                        {online ? "Online" : "Offline"}
                    </h2>

                </div>

                <div className="metric-card">

                    <p>Active Calls</p>

                    <h2>
                        {activeCalls ?? "—"}
                    </h2>

                </div>

                <div className="metric-card">

                    <p>Linphone Registration</p>

                    <h2>
                        {registered
                            ? "Connected"
                            : "Not registered"}
                    </h2>

                </div>

                <div className="metric-card">

                    <p>Processed Calls</p>

                    <h2>
                        {telephony?.processed_calls ?? "—"}
                    </h2>

                </div>

            </div>

            <div className="telephony-controls">

                <label>Authorized Test Destination</label>

                <select disabled>

                    <option>
                        1001 — Linphone
                    </option>

                </select>

                <label className="call-confirmation">

                    <input
                        type="checkbox"
                        checked={confirmed}
                        disabled={loading}
                        onChange={event =>
                            setConfirmed(
                                event.target.checked
                            )
                        }
                    />

                    I authorize this outbound test call.

                </label>

                <button

                    className="outbound-call-button"

                    disabled={!canCall}

                    onClick={makeCall}

                >

                    {loading
                        ? "Submitting..."
                        : "Start Outbound Call"}

                </button>

                {message && (

                    <p className="telephony-success">
                        {message}
                    </p>

                )}

                {error && (

                    <p className="error">
                        {error}
                    </p>

                )}

                {!registered && online && (

                    <p>
                        Open Linphone and register account 1001.
                    </p>

                )}

                {!online && (

                    <p>
                        Check the Ubuntu VM and Asterisk service.
                    </p>

                )}

            </div>

        </section>
    );
}