package io.meshctx.phone;

import android.content.Context;
import android.os.*;
import org.json.*;
import java.util.UUID;
import java.util.concurrent.*;

/**
 * One main-thread owner of the encrypted log and cursor, shared by the activity and
 * the optional messaging service. A network worker only reads an immutable snapshot.
 */
final class PhoneSync {
    private static PhoneSync instance;
    static PhoneSync get(Context context) throws Exception {
        if(instance==null)instance=new PhoneSync(context.getApplicationContext());
        return instance;
    }

    private final Handler ui=new Handler(Looper.getMainLooper());
    private final ExecutorService network=Executors.newFixedThreadPool(3);
    private final Runnable tick=this::poll;
    private final Link storage;
    private MainActivity screen;
    private MessageService service;
    private boolean busy;
    private int sequence, waitSeconds, failures;
    private Link.Wait pending;
    JSONObject session;
    boolean online, canExtract;
    long clockOffset;

    private PhoneSync(Context context)throws Exception {
        storage=new Link(context);
        session=storage.restore();
    }

    boolean background(){return service!=null;}

    void attach(MainActivity next){
        screen=next;
        if(service!=null)service.clearAlert();
        changed(true);
        cancelWait();
        schedule(0);
    }
    void detach(MainActivity current){
        if(screen!=current)return;
        screen=null;
        if(!background())online=false;
        schedule(0);
    }
    void start(MessageService next){
        service=next;
        changed(false);
        schedule(0);
    }
    void stop(MessageService current){
        if(current!=service)return;
        service=null;
        cancelWait();
        changed(false);
        schedule(0);
    }
    private void changed(boolean history){
        if(screen!=null)screen.onSyncChanged(history);
    }
    private void warn(String key){
        if(screen!=null)screen.notifyText(key);
        else if(service!=null)service.alert(key);
    }
    private void cancelWait(){
        if(pending==null)return;
        Link.Wait call=pending;
        pending=null;
        sequence++;
        busy=false;
        network.execute(call::cancel);
    }
    private void schedule(int delay){
        ui.removeCallbacks(tick);
        if(session!=null && !busy && (screen!=null || service!=null))ui.postDelayed(tick,delay);
    }
    void paired(JSONObject device)throws Exception{
        if(session!=null)throw new IllegalStateException("already paired");
        storage.save(device);
        session=device;
        sequence++;
        online=true;
        failures=0;
        changed(true);
        schedule(0);
    }
    void enqueue(JSONObject item)throws Exception{
        JSONObject next=new JSONObject(session.toString());
        JSONArray pendingItems=next.getJSONArray("outbox");
        if(pendingItems.length()>=100)throw new IllegalStateException("outbox full");
        if(item.has("jpeg")){
            for(int i=0;i<pendingItems.length();i++)
                if(pendingItems.getJSONObject(i).has("jpeg"))throw new IllegalStateException("photo pending");
        }
        pendingItems.put(item.put("nonce",UUID.randomUUID().toString()));
        storage.save(next);
        session=next;
        changed(true);
        cancelWait();
        schedule(0);
    }
    void forget(boolean request){
        if(session==null)return;
        JSONObject old=session;
        cancelWait();
        sequence++;session=null;online=false;canExtract=false;busy=false;clockOffset=0;waitSeconds=0;failures=0;
        ui.removeCallbacks(tick);
        if(request)network.execute(()->{
            try{Link.call(old,false,new JSONObject().put("forget",true));}
            catch(Exception e){ui.post(()->{if(session==null)warn("offline");});}
        });
        try{storage.clear();}catch(Exception e){warn("error");}
        if(service!=null)service.finishLink();
        changed(true);
    }
    private void poll(){
        if(session==null || busy || (screen==null && service==null))return;
        final JSONObject addr=session;
        final JSONObject item=addr.optJSONArray("outbox").optJSONObject(0);
        final int wait=screen==null && item==null ? waitSeconds : 0;
        final Link.Wait call=wait>0 ? new Link.Wait() : null;
        pending=call;
        final int seq=++sequence;
        busy=true;
        network.execute(()->{
            try{
                JSONObject body=new JSONObject().put("after",addr.getLong("after"));
                if(item!=null)body.put("post",item);
                if(wait>0)body.put("wait",wait);
                JSONObject reply=Link.call(addr,false,body,call);
                ui.post(()->{
                    if(seq!=sequence)return;
                    pending=null;busy=false;
                    try{apply(reply,item);}
                    catch(Exception e){failed(e,item);}
                });
            }catch(Exception e){
                ui.post(()->{
                    if(seq!=sequence)return;
                    pending=null;busy=false;
                    failed(e,item);
                });
            }
        });
    }
    private void apply(JSONObject reply,JSONObject item)throws Exception{
        JSONArray incoming=reply.getJSONArray("messages");
        boolean supported=reply.optBoolean("questions",false);
        canExtract=reply.optBoolean("extract",false);
        waitSeconds=Math.max(0,Math.min(18,reply.optInt("wait_limit")));
        boolean dirty=incoming.length()>0 || item!=null || supported!=session.optBoolean("questions");
        boolean received=false;
        if(dirty){
            JSONObject next=new JSONObject(session.toString());
            JSONArray history=next.getJSONArray("history");
            if(item!=null && !reply.isNull("saved"))next.getJSONArray("outbox").remove(0);
            for(int n=0;n<incoming.length();n++){
                JSONObject message=incoming.getJSONObject(n);
                next.put("after",message.getLong("id"));
                history.put(message);
                if("pc".equals(message.optString("sender")))received=true;
            }
            while(history.length()>120)history.remove(0);
            next.put("ttl",reply.getInt("action_ttl")).put("questions",supported);
            // The next cursor is sent only after the encrypted local commit.
            storage.save(next);
            session=next;
        }
        clockOffset=reply.getLong("now")-SystemClock.elapsedRealtime()/1000;
        online=true;failures=0;
        changed(dirty);
        if(received && screen==null && service!=null)service.alert("newMail");
        boolean drain=session.getJSONArray("outbox").length()>0 || incoming.length()>0;
        schedule(drain ? 120 : screen!=null ? 2300 : waitSeconds>0 ? 300 : 5000);
    }
    private void failed(Exception e,JSONObject item){
        online=false;
        if(e instanceof Link.Rejected){warn("lost");forget(false);return;}
        if(e instanceof Link.Conflict && item!=null){
            try{
                JSONObject next=new JSONObject(session.toString());
                next.getJSONArray("outbox").remove(0);
                storage.save(next);session=next;changed(true);
            }catch(Exception ignored){/* leave the original item available for retry */}
            warn(item.optBoolean("extract")?"extractFailed":"error");
        }
        changed(false);
        failures=Math.min(4,failures+1);
        schedule(screen!=null ? 3600 : (2000 << failures));
    }
}
