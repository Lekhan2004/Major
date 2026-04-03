from datetime import datetime,timedelta
now = datetime.now()
defOrder=[
  "Recharges",
  "Tuition Fee",
  "Super Card",
  "Super Account",
  "Flights",
  "Super Trades",
  "Check Score",
  "Super FD"
]
users=[{
    "id":"1",
    "name":"Alice",
    "priorities": {
        "Super Card": {
            "priority":1,
            "valid_time":now +timedelta(days=1),
            "signal_time":now,
            "rank":2
        },
        "Flights": {
            "priority": 1,
            "valid_time": now + timedelta(days=1),
            "signal_time": now,
            "rank": 5
        }
    }
},
{
    "id": "2",
    "name": "Bob",
    "priorities": {
        "Flights": {
            "priority": 1,
            "valid_time": now + timedelta(days=1),
            "signal_time": now,
            "rank": 1
        }
    }
},
{
    "id":"3",
    "name":"Charlie",
    "priorities":{}
},
{
    "id":"4",
    "name":"David",
    "priorities":{}
},
{
    "id": "5",
    "name": "Eve",
    "priorities": {
        "Check Score": {
            "priority": 3,
            "valid_time": now + timedelta(days=1),
            "signal_time": now,
            "rank": 1
        }
    }
}]
def compute_final(user):
    temp=[]
    for i,item in enumerate(defOrder):
        if item in user["priorities"]:
            p=user["priorities"][item]
            if p["valid_time"]>now:
                temp.append((0,p["priority"],-p["rank"],i,item))
            else:
                temp.append((1,i,0,i,item))
        else:
            temp.append((1,i,0,i,item))
    temp.sort()
    return [e[-1] for e in temp]

for user in users:
    finalorder=compute_final(user)
    print(user["name"])
    x=1
    for i in finalorder:
        print(f"Position{x}:{i}")
        x+=1
    print("\n---------------------------------")