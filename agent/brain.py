import numpy as np
try:
    from sklearn.ensemble import IsolationForest
except (ImportError, OSError):
    IsolationForest = None


class ThreatBrain:
    def __init__(self):
        # Realistic normal baseline data (200 samples):
        # normal entropy ~3.8 (2.0-5.5), normal io_velocity 0-15, zero extension churn
        np.random.seed(42)
        entropy = np.random.normal(3.8, 0.6, 200).clip(2.0, 5.5)
        io_velocity = np.random.uniform(0, 15, 200)
        churn = np.random.uniform(0, 0.2, 200)
        
        self.X_train = np.column_stack((entropy, io_velocity, churn))

        if IsolationForest is not None:
            self.model = IsolationForest(
                contamination=0.02,
                n_estimators=100,
                random_state=42
            )
            self.model.fit(self.X_train)
        else:
            self.model = None

    def analyze(self, entropy, io_velocity, extension_churn):
        if self.model is not None:
            X_test = np.array([[entropy, io_velocity, extension_churn]])
            prediction = self.model.predict(X_test)[0]
            score = float(self.model.decision_function(X_test)[0])
        else:
            # Lightweight statistical fallback when scipy/sklearn DLLs cannot map in low virtual memory
            z_ent = max(0.0, (entropy - 5.5) / 2.3)
            z_io = max(0.0, (io_velocity - 15.0) / 35.0)
            z_churn = max(0.0, extension_churn / 3.0)
            risk = max(z_ent, z_io, z_churn)
            prediction = -1 if risk >= 1.0 else 1
            score = 0.15 - (0.45 * risk)

        # Require actual elevated signals (high entropy, high I/O burst, or ransomware extension churn)
        has_attack_signal = (
            entropy >= 7.0 or
            io_velocity >= 35 or
            extension_churn >= 2
        )
        is_threat = bool((prediction == -1 and has_attack_signal) or extension_churn >= 3 or entropy >= 7.8)

        if not is_threat and not has_attack_signal:
            score = max(score, 0.05)
            threat_level = 'NORMAL'
        elif score > 0 and not has_attack_signal:
            threat_level = 'NORMAL'
        elif extension_churn >= 5 or entropy >= 7.8 or score <= -0.25:
            threat_level = 'CRITICAL'
        elif score <= -0.1 or io_velocity >= 50:
            threat_level = 'HIGH'
        else:
            threat_level = 'ELEVATED'
            
        confidence = abs(score) * 100
        
        if is_threat:
            recommendation = 'INITIATE_LOCKDOWN'
        elif threat_level == 'ELEVATED':
            recommendation = 'INCREASE_MONITORING'
        else:
            recommendation = 'CONTINUE_MONITORING'

        return {
            'is_threat': is_threat,
            'anomaly_score': float(score),
            'confidence': float(confidence),
            'threat_level': threat_level,
            'recommendation': recommendation
        }

    def get_status(self):
        return {
            'status': 'active',
            'model': 'IsolationForest',
            'contamination': 0.05,
            'n_estimators': 100
        }
