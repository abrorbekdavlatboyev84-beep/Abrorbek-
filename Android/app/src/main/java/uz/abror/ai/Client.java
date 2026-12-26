package uz.abror.ai;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import org.json.*;

/** HTTPS only, fixed endpoints, no redirects. Server keys are never on the phone. */
public final class Client {
    public static class AuthException extends IOException {AuthException(String s){super(s);}}
    public interface Delta {void update(String text);}
    public final String base,mode;
    public volatile String token="";
    private volatile HttpURLConnection active;
    public Client(String address,String mode) throws Exception {
        URI u=new URI(address.trim());
        if(!"https".equalsIgnoreCase(u.getScheme())||u.getHost()==null||u.getUserInfo()!=null||u.getQuery()!=null||u.getFragment()!=null||
            !(u.getPath()==null||u.getPath().isEmpty()||u.getPath().equals("/")))throw new IOException("Faqat HTTPS asosiy manzilni kiriting.");
        if(mode.equals("local")&&!u.getHost().toLowerCase(java.util.Locale.ROOT).endsWith(".ts.net"))throw new IOException("Lokal rejimga Tailscale .ts.net HTTPS manzili kerak.");
        this.base=u.toString().replaceAll("/+$","");this.mode=mode;
    }
    private HttpURLConnection open(String path,byte[] b,String ctype,boolean auth,boolean track) throws Exception{
        HttpURLConnection c=(HttpURLConnection)new URL(base+path).openConnection();
        c.setInstanceFollowRedirects(false);c.setConnectTimeout(12000);c.setReadTimeout(90000);c.setRequestMethod("POST");
        c.setDoOutput(true);c.setFixedLengthStreamingMode(b.length);c.setRequestProperty("Content-Type",ctype);
        if(auth)c.setRequestProperty("Authorization","Bearer "+token);
        if(path.equals("/transcribe"))c.setRequestProperty("X-Abror-Voice-Consent","yes");
        if(track)active=c;
        try(OutputStream out=c.getOutputStream()){out.write(b);}
        catch(Exception e){c.disconnect();if(active==c)active=null;throw e;}
        return c;
    }
    private static byte[] read(InputStream in,int limit) throws IOException{
        try(InputStream i=in;ByteArrayOutputStream o=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];int n;while((n=i.read(buf))!=-1){if(o.size()+n>limit)throw new IOException("Javob juda katta.");o.write(buf,0,n);}return o.toByteArray();
        }
    }
    private void verify(HttpURLConnection c)throws Exception{
        int status=c.getResponseCode();if(status>=200&&status<300)return;
        String reason="Aloqa HTTP "+status;
        try{InputStream e=c.getErrorStream();if(e!=null)reason=new JSONObject(new String(read(e,12000),StandardCharsets.UTF_8)).optString("error",reason);}catch(Exception ignored){}
        if(status==403)throw new AuthException(reason);
        throw new IOException(reason);
    }
    private byte[] request(String path,byte[] data,String mime,boolean auth,int max,boolean track)throws Exception{
        HttpURLConnection c=open(path,data,mime,auth,track);
        try{verify(c);return read(c.getInputStream(),max);}
        finally{c.disconnect();if(active==c)active=null;}
    }
    private byte[] json(JSONObject o){return o.toString().getBytes(StandardCharsets.UTF_8);}
    private JSONObject object(byte[] b)throws JSONException{return new JSONObject(new String(b,StandardCharsets.UTF_8));}
    public JSONArray pair(String code)throws Exception{
        JSONObject o=object(request("/pair",json(new JSONObject().put("code",code)),"application/json",false,600000,true));
        token=o.getString("token");return o.optJSONArray("messages");
    }
    public String transcribe(byte[] wav)throws Exception{
        return object(request("/transcribe",wav,"audio/wav",true,12000,true)).optString("text","").trim();
    }
    public String chat(String q,String role,boolean spoken,Delta cb)throws Exception{
        JSONObject body=new JSONObject().put("question",q).put("assistant",role).put("spoken",spoken);
        HttpURLConnection c=open("/chat",json(body),"application/json",true,true);
        StringBuilder answer=new StringBuilder();boolean done=false;
        try{
            verify(c);
            try(BufferedReader r=new BufferedReader(new InputStreamReader(c.getInputStream(),StandardCharsets.UTF_8))){
                String line;long last=0;
                while((line=r.readLine())!=null){
                    if(line.length()>1000000)throw new IOException("Server javobi juda katta.");
                    if(line.trim().isEmpty())continue;
                    JSONObject o=new JSONObject(line);String type=o.optString("type");
                    if(type.equals("error"))throw new IOException(o.optString("error","AI xatosi"));
                    if(type.equals("cancelled"))throw new IOException("Javob to‘xtatildi.");
                    if(type.equals("delta"))answer.append(o.optString("text"));
                    if(type.equals("replace")){answer.setLength(0);answer.append(o.optString("text"));}
                    if(answer.length()>18000)throw new IOException("Javob juda uzun.");
                    if(System.currentTimeMillis()-last>160){cb.update(answer.toString());last=System.currentTimeMillis();}
                    if(type.equals("done")){done=true;break;}
                }
            }
            if(!done||answer.toString().trim().isEmpty())throw new IOException("To‘liq javob kelmadi.");
            cb.update(answer.toString());return answer.toString().trim();
        } finally{c.disconnect();if(active==c)active=null;}
    }
    public byte[] speech(String t,String role)throws Exception{
        return request("/speech",json(new JSONObject().put("text",t).put("assistant",role).put("confirmed",true).put("role_voice",false)),"application/json",true,3000000,true);
    }
    public void abort(){HttpURLConnection c=active;if(c!=null)c.disconnect();}
    public void cancel(){try{request("/cancel",json(new JSONObject()),"application/json",true,12000,false);}catch(Exception ignored){}}
    public void logout(){try{request("/logout",json(new JSONObject()),"application/json",true,12000,false);}catch(Exception ignored){}finally{token="";}}
}
