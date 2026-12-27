import sqlite3
from flask import Flask, render_template, request

app = Flask(__name__)

PARTIES = ["PDP", "DPP", "ACN", "PPA", "CDC", "JP", "ANPP", "LABOUR", "CPP"]
DB_NAME = "bincom.db"


def get_db():
  return sqlite3.connect(DB_NAME)


def to_int(value):
  try:
    return int(value.strip())
  except (ValueError, AttributeError):
    return 0


@app.route("/", methods=["GET", "POST"])
def question_1():
  db = get_db()
  cur = db.cursor()

  cur.execute("""
        SELECT uniqueid, polling_unit_name
        FROM polling_unit
        WHERE polling_unit_name IS NOT NULL AND TRIM(polling_unit_name) != ''
        ORDER BY polling_unit_name
        """)
  polling_units = cur.fetchall()

  results = []
  submitted = False

  if request.method == "POST":
    submitted = True
    pu_id = request.form.get("polling_unit_uniqueid")
    if pu_id:
      cur.execute(
          """
                SELECT polling_unit.polling_unit_name,
                       announced_pu_results.party_abbreviation,
                       announced_pu_results.party_score
                FROM polling_unit
                JOIN announced_pu_results
                  ON polling_unit.uniqueid = announced_pu_results.polling_unit_uniqueid
                WHERE polling_unit.uniqueid = ?
                """,
          (pu_id,),
      )
      results = cur.fetchall()

  db.close()
  return render_template(
      "polling_unit.html",
      polling_units=polling_units,
      results=results,
      submitted=submitted,
  )


@app.route("/lga", methods=["GET", "POST"])
def question_2():
  db = get_db()
  cur = db.cursor()

  cur.execute("""
        SELECT DISTINCT lga.lga_id, lga.lga_name
        FROM lga
        JOIN polling_unit ON lga.lga_id = polling_unit.lga_id
        JOIN announced_pu_results ON polling_unit.uniqueid = announced_pu_results.polling_unit_uniqueid
        ORDER BY lga.lga_name
        """)
  lgas = cur.fetchall()

  party_totals = []
  grand_total = 0
  submitted = False

  if request.method == "POST":
    submitted = True
    lga_id = request.form.get("lga_id")
    if lga_id:
      cur.execute(
          """
                SELECT announced_pu_results.party_abbreviation,
                       SUM(announced_pu_results.party_score)
                FROM polling_unit
                JOIN announced_pu_results
                  ON polling_unit.uniqueid = announced_pu_results.polling_unit_uniqueid
                WHERE polling_unit.lga_id = ?
                GROUP BY announced_pu_results.party_abbreviation
                ORDER BY announced_pu_results.party_abbreviation
                """,
          (lga_id,),
      )
      party_totals = cur.fetchall()
      grand_total = sum(row[1] or 0 for row in party_totals)

  db.close()
  return render_template(
      "lga_results.html",
      lgas=lgas,
      party_totals=party_totals,
      grand_total=grand_total,
      submitted=submitted,
  )


@app.route("/new-pu", methods=["GET", "POST"])
def question_3():
  db = get_db()
  cur = db.cursor()

  cur.execute("SELECT lga_id, lga_name FROM lga ORDER BY lga_name")
  lgas = cur.fetchall()

  cur.execute("SELECT uniqueid, ward_name FROM ward ORDER BY ward_name")
  wards = cur.fetchall()

  message = None

  if request.method == "POST":
    pu_name = request.form.get("polling_unit_name", "").strip()
    pu_number = request.form.get("polling_unit_number", "").strip()
    lga_id = request.form.get("lga_id")
    ward_id = request.form.get("ward_id")
    entered_by = request.form.get("entered_by", "candidate").strip() or "candidate"

    if pu_name and pu_number and lga_id and ward_id:
      cur.execute("SELECT COALESCE(MAX(uniqueid), 0) + 1 FROM polling_unit")
      new_id = cur.fetchone()[0]

      cur.execute(
          """
                INSERT INTO polling_unit
                    (uniqueid, ward_id, lga_id, uniquewardid, polling_unit_number,
                     polling_unit_name, entered_by_user, date_entered, user_ip_address)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'), '127.0.0.1')
                """,
          (new_id, ward_id, lga_id, ward_id, pu_number, pu_name, entered_by),
      )

      for party in PARTIES:
        score = to_int(request.form.get("score_" + party, "0"))
        cur.execute(
            """
                    INSERT INTO announced_pu_results
                        (polling_unit_uniqueid, party_abbreviation, party_score,
                         entered_by_user, date_entered, user_ip_address)
                    VALUES (?, ?, ?, ?, datetime('now'), '127.0.0.1')
                    """,
            (new_id, party, score, entered_by),
        )

      db.commit()
      message = f"Saved '{pu_name}' (ID: {new_id}) with all party scores."
    else:
      message = "Please fill in polling unit name, number, LGA, and ward."

  db.close()
  return render_template(
      "add_pu.html", lgas=lgas, wards=wards, parties=PARTIES, message=message
  )


if __name__ == "__main__":
  app.run(debug=True)
