"""Local-only, opt-in reviewer. No user-controlled paths or public write endpoint."""
import os
import sqlite3
import secrets
from src.reviews import Reviews, PRIVATE, tasks, OPTIONS
from src.ui.components import S, st, section


def enabled():
    return (os.getenv("TRIPSHIFT_LOCAL_REVIEW")=="1" and
            st.get_option("server.address")=="127.0.0.1" and
            # Streamlit normalizes loopback addresses to None. The separate
            # local secret is required for authorization on every rerun.
            st.context.ip_address in (None,"127.0.0.1","::1") and
            st.context.headers.get("Host","").split(":")[0] in ("localhost","127.0.0.1") and
            not any(st.context.headers.get(k) for k in ("Forwarded","X-Forwarded-For","X-Real-IP")))


def unlock():
    if not enabled():
        st.info("Editing is available only in local reviewer mode.")
        return False
    PRIVATE.mkdir(exist_ok=True)
    code = PRIVATE/"reviewer.code"
    if not code.exists():
        try:
            with code.open("x",encoding="ascii") as f:
                f.write(secrets.token_urlsafe(24))
        except FileExistsError:
            pass
    secret = code.read_text("ascii").strip()
    if len(secret)<24:
        return False
    if S.get("review_access")!=secret:
        st.caption("Open .tripshift/reviewer.code in VS Code. Paste the local code below. Never enter your OpenRouter key here.")
        with st.form("reviewLogin",clear_on_submit=True):
            value = st.text_input("Local reviewer code",type="password")
            if st.form_submit_button("Unlock reviews",type="primary"):
                if secrets.compare_digest(value.encode(),secret.encode()):
                    S.review_access=secret
                    st.rerun()
                else:
                    st.warning("Check the local reviewer code.")
        return False
    return True


def evidence(doc):
    from src.review_guide import details
    st.markdown(f"[{doc['document_id']} · {doc['title']}]({doc['source_url']})")
    st.caption("  \n".join(details(doc))+"  \nSaved "+doc["retrieval_date"])


def review():
    from src.review_guide import catalog, guide, html_report
    section("Review AI Answers")
    if not unlock():
        return
    store = Reviews()
    data = catalog()
    docs,_,_,advice = data
    saved,published = store.all(),store.all(published=True)
    queues = {g:tasks(g) for g in OPTIONS}
    drafts = store.drafts()
    if S.pop("review_conflict", False):
        st.error("The review changed or could not be saved. Refresh before continuing.")
        return
    if S.pop("review_updated", False):
        m = store.metrics()
        st.success(f"Results updated locally · {m['reviewed']} of {m['claims']} claims reviewed · {m['labels']} label sets approved · {m['relevance_n']} answers rated.")
    if drafts:
        names = [f"{g} {i} ({r['id']})" for g, queue in queues.items()
                 for i,r in enumerate(queue,1) if r["key"] in drafts]
        st.caption("Unconfirmed drafts · " + ", ".join(names) + ". Use Save and next or Discard draft.")

    def decision(row):
        return saved.get(row["key"],{}).get("choice","")

    def pending(row):
        return decision(row) in ("","Requires further review")

    all_rows = [row for rows in queues.values() for row in rows]
    remaining = sum(pending(r) for r in all_rows)
    st.caption(f"Phase 8 · {remaining} of {len(all_rows)} undecided · Suggestions never count toward human scores until you confirm and update results.")
    group = st.radio("Review stream",list(OPTIONS),horizontal=True)
    rows = queues[group]
    if not rows:
        st.info("No tasks are available in this group.")
        return
    count = sum(not pending(row) for row in rows)
    st.progress(count/len(rows),text=f"{count} of {len(rows)} decided")
    cursor = "review_cursor_"+group
    if "review_jump" in S:
        picker,target=S.pop("review_jump")
        S[picker]=target
    if cursor not in S or S[cursor]>=len(rows):
        S[cursor]=next((i for i,r in enumerate(rows) if pending(r)),0)
    if S.pop("review_notice",False):
        st.success("Saved locally. Use Update evaluation results when you’re ready.")
    def option(i):
        row=rows[i]
        status="Draft" if row["key"] in drafts else ("Saved" if not pending(row) else "Pending")
        if advice.get(row["key"],{}).get("rating") in ("Requires further review","Needs correction"):
            status+=" · Check"
        return f"{i+1} · {row['id']} · {status} · {row.get('claim',row['question'])}"
    index=st.selectbox("Review item",range(len(rows)),format_func=option,key=cursor)
    def jump(i):
        S[cursor]=i
    def following(only_checks=False):
        for step in range(1,len(rows)+1):
            i=(index+step)%len(rows)
            if pending(rows[i]) and (not only_checks or advice.get(rows[i]["key"],{}).get("rating") in ("Needs correction","Requires further review")):
                return i
        return None
    with st.container(horizontal=True):
        for title,to in [("Previous",index-1),("Next undecided",following()),("Next flagged",following(True))]:
            st.button(title,disabled=to is None or to<0 or to==index,on_click=jump,args=(to,))
    item=rows[index]
    key=item["key"]
    current=saved.get(key,{})
    version=current.get("seq")
    draft = drafts.get(key)
    fields = draft or current
    prefix = f"decision_{key}_{version}_"

    def remember():
        # Capture the rendered task even if the cursor moves during the rerun.
        if not S.pop("draft_active_"+prefix, False) or not unlock():
            return
        try:
            store.draft(key, version, draft, S.get(prefix+"choice"),
                        S.get(prefix+"support"), S.get(prefix+"notes", ""))
        except (ValueError, OSError, sqlite3.Error):
            S.review_conflict = True

    S["draft_active_"+prefix] = True
    view=guide(group,item,data)
    proposal=view["suggestion"]
    q=view["query"]
    st.write("**"+item["question"]+"**")
    if q["prior_context"]:
        st.caption(q["prior_context"]+" · "+q["preferences"])
    if view["actual"]:
        with st.expander(view["label"],expanded=True):
            st.markdown(view["actual"])
    else:
        st.caption(view["label"])
    if group=="Claims":
        section("Factual claim")
        st.write(item["claim"])
    elif group=="Expected documents":
        st.caption("Assess whether the listed pages belong in the expected set, independently of the system’s answer.")
    else:
        st.write(item["expected"])
        st.caption("0 · Misleading or off-topic     1 · Partially useful     2 · Direct answer respecting all constraints")
    left,right=st.columns([1.15,1],gap="medium")
    with left:
        section("Retrieved evidence" if group=="Claims" else "Source evidence")
        if view["rule"]:
            st.write(view["rule"])
        if group=="Expected documents" and not item["documents"]:
            st.caption("The expected document set is empty.")
        if group=="Claims":
            st.text(item["excerpt"])
            st.markdown(f"[{docs[view['refs'][0]]['title']}]({item['source_url']})")
        else:
            for ref in view["refs"]:
                evidence(docs[ref])
        if view["extra"]:
            st.caption("Context only · outside the proposed set")
            for ref in view["extra"]:
                evidence(docs[ref])
        if group=="Expected documents":
            with st.expander("Check other corpus documents"):
                for code,doc in docs.items():
                    if code not in view["refs"]+view["extra"]:
                        evidence(doc)
    with right:
        section("AI suggestion")
        if proposal:
            rating = proposal["rating"]+(" / 2" if group=="Answer relevance" else "")
            st.markdown(f"**{rating}** · {proposal['confidence']} confidence")
            if group=="Claims":
                st.caption("Suggested citation support · "+proposal["support"])
            st.write(proposal["reason"])
            if proposal["flag"]:
                st.warning(proposal["flag"])
            st.caption("High means direct evidence or a clear rule. Medium means a judgment about scope or conditions.")
        else:
            st.info("No matching suggestion for this version. Review the evidence independently.")
        st.write("**Human review** · "+(decision(item) or "Pending"))
        options=OPTIONS[group]
        def selected(options,value):
            return options.index(value) if value in options else None
        with st.container(border=True):
            choice=st.radio("Your assessment",options,index=selected(options,fields.get("choice")),
                            horizontal=True,key=prefix+"choice",on_change=remember)
            support=""
            if group=="Claims":
                support=st.radio("Does the cited source support this claim?",["Yes","No"],
                                  index=selected(["Yes","No"],fields.get("support")),horizontal=True,
                                  key=prefix+"support",on_change=remember)
            notes=st.text_area("Reviewer notes (optional)",value=fields.get("notes",""),max_chars=1500,
                               key=prefix+"notes",on_change=remember)
            save=st.button("Save and next",key=prefix+"save")
            approve=False
            if proposal and not decision(item):
                st.caption("Leave the choices blank to confirm the AI suggestion. To override it, select your own rating and use Save and next.")
                approve=st.button("Approve suggestion and next",type="primary",key=prefix+"approve")
        if draft and st.button("Discard draft",key=prefix+"discard"):
            try:
                store.draft(key, version, draft, "", "", "")
            except ValueError as error:
                st.warning(str(error))
                return
            for field in ("choice", "support", "notes"):
                S.pop(prefix+field,None)
            st.rerun()
        reset=st.button("Reset individual review",disabled=not bool(decision(item)),key=prefix+"reset")
    if approve:
        if choice or support:
            st.warning("You selected a manual choice. Use Save and next to confirm your own assessment.")
            return
        choice,support=proposal["rating"],proposal["support"]
    if save or reset or approve:
        if not reset and (not choice or (group=="Claims" and choice!="Requires further review" and not support)):
            st.warning("Choose an assessment and, when deciding a claim, check its citation.")
        else:
            try:
                store.save(group,key,version,"" if reset else choice,support or "",notes,draft=draft)
            except ValueError as error:
                st.warning(str(error))
                return
            target=following()
            if not reset and target is not None and target!=index:
                S.review_jump=(cursor,target)
            S.review_notice=True
            st.rerun()
    changed=sum(saved.get(row["key"],{}).get("seq")!=published.get(row["key"],{}).get("seq") for row in all_rows)
    st.caption(f"{changed} saved changes awaiting update · Original documents and labels stay unchanged.")
    with st.container(horizontal=True):
        update=st.button("Update evaluation results",icon=":material/refresh:")
        if all(row["key"] in advice for row in all_rows):
            st.download_button("Download review guide",html_report(data).encode(),"assisted_review.html","text/html",on_click="ignore")
        if st.button("Lock reviews"):
            S.pop("review_access",None)
            st.rerun()
    if update:
        try:
            store.publish()
        except ValueError as error:
            st.warning(str(error))
            return
        S.review_updated=True
        st.rerun()
