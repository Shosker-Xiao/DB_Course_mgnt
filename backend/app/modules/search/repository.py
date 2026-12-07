from __future__ import annotations

from sqlalchemy.engine import Connection

from app.db.procs import exec_multi, query_all


def search(conn: Connection, keyword: str | None, college_id: str | None,
           nature: str | None, semester_id: str | None, sort: str | None,
           page: int, size: int) -> tuple[list[dict], int]:
    sets = exec_multi(conn, """
        EXEC dbo.sp_SearchCourse @关键词=:kw, @学院号=:cid, @性质=:nature,
             @学期号=:sem, @排序=:sort, @页=:page, @页大小=:size
    """, {"kw": keyword, "cid": college_id, "nature": nature, "sem": semester_id,
          "sort": sort or "default", "page": page, "size": size})
    rows = sets[0] if sets else []
    total = int(sets[1][0]["总数"]) if len(sets) > 1 and sets[1] else 0
    return rows, total


def compare(conn: Connection, course_ids: list[str], semester_id: str | None) -> list[dict]:
    if not course_ids:
        return []
    params: dict = {}
    placeholders = []
    for idx, cid in enumerate(course_ids[:5]):
        key = f"c{idx}"
        params[key] = cid
        placeholders.append(f":{key}")
    sem_clause = ""
    if semester_id:
        sem_clause = "AND v.学期号 = :sem"
        params["sem"] = semester_id
    return query_all(conn, f"""
        SELECT c.课程号 AS course_id, c.课程名 AS course_name, c.学分 AS credit,
               c.学时 AS hours, c.课程性质 AS nature, co.学院名 AS college,
               ISNULL(MAX(v.教学班数), 0) AS section_count,
               ISNULL(MAX(v.选课人数), 0) AS enroll_count,
               CAST(AVG(v.平均分) AS DECIMAL(5,2)) AS avg_score,
               CAST(AVG(v.及格率) AS DECIMAL(5,2)) AS pass_rate
        FROM dbo.课程 c
        JOIN dbo.学院 co ON co.学院号=c.开课学院号
        LEFT JOIN dbo.vw_CourseStats v ON v.课程号=c.课程号 {sem_clause}
        WHERE c.课程号 IN ({', '.join(placeholders)})
        GROUP BY c.课程号, c.课程名, c.学分, c.学时, c.课程性质, co.学院名
        ORDER BY c.课程号
    """, params)
