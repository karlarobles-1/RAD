from collections import defaultdict
from datetime import datetime
import json
import os
import pickle
import time

PROFILE_FILE = "users_profiles.pkl"

def Load_Profiles():
    if os.path.exists(PROFILE_FILE):
        with open(PROFILE_FILE, "rb") as f:
            data = pickle.load(f)
            return data, {k: v.clone() for k, v in data.items()}
    else:
        return defaultdict(UserProfile), {}

def Save_Profiles(usersHistory):
    with open(PROFILE_FILE, "wb") as f:
        pickle.dump(usersHistory, f)

class UserProfile:
    def __init__(self, user_id=None):
        self.user_id = user_id
        self.timeRange = [0, 0, 0, 0]
        self.totalRecords = 0
        self.irregularRange = [0, 0, 0, 0]
        self.totalIrregular = 0

    def clone(self):
        c = UserProfile(self.user_id)  
        c.timeRange = self.timeRange[:]
        c.totalRecords = self.totalRecords
        c.irregularRange = self.irregularRange[:]
        c.totalIrregular = self.totalIrregular
        return c

    def Update_Statistics(self, record):
        hour = record['Date'].hour
        idx = self.map_hour_to_range(hour)
        self.timeRange[idx] += 1
        self.totalRecords += 1

        if record['isIrregular'] == 1:
            self.irregularRange[idx] += 1
            self.totalIrregular += 1

    @staticmethod
    def map_hour_to_range(hour):
        if hour < 6:
            return 0
        elif hour < 12:
            return 1
        elif hour < 18:
            return 2
        else:
            return 3

def ChangeAlert(userNumber, changeList, date):
    return {
        'user': userNumber,
        'changes': changeList,
        'date': date
    }

def ThrowAlert(alert):
    fecha = alert['date']
    dia = ['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'][fecha.weekday()]

    for c in alert['changes']:
        print(f"ALERTA: {alert['user']} - {fecha.strftime('%d/%m/%Y')}")
        franja = ['00-05h','06-11h','12-17h','18-23h'][c['range']]
        print(f"  → Actividad inesperada el {dia} en la franja {franja}:")
        print(f"     - Proporción total     : actual={c['current_rec']:.2%}, umbral={c['threshold_rec']:.2%}")
        print(f"     - Proporción irregular: actual={c['current_irreg']:.2%}, umbral={c['threshold_irreg']:.2%}\n")
     

def Analyze_Behavior(currentP, historicalP, th_rec, th_irreg, minNumRec):
    changeList = []
    if currentP.totalRecords > minNumRec and currentP.totalIrregular > 0:
        for i in range(4):
            if currentP.irregularRange[i] > 0:
                p_current = currentP.timeRange[i] / currentP.totalRecords
                p_hist = historicalP.timeRange[i] / historicalP.totalRecords if historicalP.totalRecords > 0 else 0
                changeTh = p_hist + th_rec

                p_irregular= currentP.irregularRange[i] / currentP.totalRecords

                if p_current > changeTh and p_irregular > th_irreg:

                    change = {
                        'range': i,
                        'current_rec': p_current,
                        'threshold_rec': changeTh,
                        'current_irreg': p_irregular,
                        'threshold_irreg': th_irreg
                    }

                    changeList.append(change)

    return changeList

def RAD(records, detect=True, th_rec=0.3, th_irreg=0.1, minNumRec=500):
    currentDate = None
    activeUsers = set()
    usersHistory = defaultdict(UserProfile)
    tmpUsersHistory = {}
    changeDetected = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0]))

    if detect:
        usersHistory, tmpUsersHistory = Load_Profiles()

    for r in records:
        userNumber = r['userNumber']
        if detect:
            recordDate = r['Date'].date()
            if recordDate != currentDate:
                for activeUser in activeUsers:
                    histProfile = tmpUsersHistory[activeUser] if activeUser in tmpUsersHistory else UserProfile()

                    changeList = Analyze_Behavior(
                        usersHistory[activeUser],
                        histProfile,
                        th_rec,
                        th_irreg,
                        minNumRec
                    )

                    if changeList:
                        for change in changeList:
                            changeDetected[currentDate][activeUser][change['range']] = usersHistory[activeUser].timeRange[change['range']]

                        alert = ChangeAlert(activeUser, changeList, currentDate)
                        ThrowAlert(alert)

                activeUsers.clear()
                tmpUsersHistory = {
                    uid: profile.clone()
                    for uid, profile in usersHistory.items()
                }
                currentDate = recordDate

            activeUsers.add(userNumber)

        if userNumber not in usersHistory:
            usersHistory[userNumber] = UserProfile(user_id=userNumber)
        usersHistory[userNumber].Update_Statistics(r)
   
    Save_Profiles(usersHistory)
    return changeDetected      



if __name__ == "__main__":

    records = [
        {"Date": datetime(2024, 5, 6, 22, 30), "userNumber": "192.168.1.25", "isIrregular": 1},
        {"Date": datetime(2024, 5, 6, 22, 35), "userNumber": "192.168.1.25", "isIrregular": 1},
        {"Date": datetime(2024, 5, 6, 22, 40), "userNumber": "192.168.1.25", "isIrregular": 1},
        {"Date": datetime(2024, 5, 6, 22, 45), "userNumber": "192.168.1.25", "isIrregular": 1},
        {"Date": datetime(2024, 5, 7, 9, 0),   "userNumber": "192.168.1.25", "isIrregular": 0},
        {"Date": datetime(2024, 5, 7, 10, 0),  "userNumber": "10.0.0.50", "isIrregular": 1}
    ]

    records = sorted(records, key=lambda r: r["Date"])

    start_time = time.time()

    changeDetected = RAD(
        records,
        detect=True,
        th_rec=0.3,
        th_irreg=0.1,
        minNumRec=2
    )

    print(f"\nTiempo total de ejecución: {time.time() - start_time:.2f} segundos")

    changeDetected_json = {
        date.strftime('%Y-%m-%d'): dict(users)
        for date, users in changeDetected.items()
    }

    with open("changeDetected.json", "w") as f:
        json.dump(changeDetected_json, f, indent=2)