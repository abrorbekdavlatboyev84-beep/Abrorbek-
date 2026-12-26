package uz.abror.ai;
import java.util.Locale;
import java.util.regex.*;
public final class WakeCommand {
    private static final Pattern CALL=Pattern.compile("(?isu)^\\s*(?:(?:salom|assalomu alaykum|hey|hello)[\\s,.:!?-]+)?(jarvis|jarviz|jarwis|jarves|djarvis|джарвис|friday|frayday|fray dey|фрайдей|edith|edit|эдит)(?=$|[\\s,.:!?-])[,.:!?\\s-]*(.*)$");
    public final String role,question;
    private WakeCommand(String r,String q){role=r;question=q;}
    public static WakeCommand parse(String text){
        Matcher m=CALL.matcher(text);if(!m.matches())return null;
        String name=m.group(1).toLowerCase(Locale.ROOT);
        String role=name.startsWith("fr")||name.startsWith("фр")?"friday":name.startsWith("ed")||name.startsWith("эд")?"edith":"jarvis";
        return new WakeCommand(role,m.group(2).trim());
    }
    public static String norm(String text){
        return text.toLowerCase(Locale.ROOT).replaceAll("[’‘ʻ'`]", "").replaceAll("[^\\p{L}\\p{N}]+"," ").trim();
    }
    public static boolean stop(String text){
        String n=norm(text);
        return n.equals("toxtat")||n.equals("suhbatni toxtat")||n.equals("tinglashni toxtat")||n.equals("ovozni toxtat");
    }
    public static String name(String role){return role.toUpperCase(Locale.ROOT);}
    public static String greeting(String role){
        if(role.equals("friday"))return "Abrorbek, qanday texnik yordam kerak?";
        if(role.equals("edith"))return "Eshitaman, Abrorbek.";
        return "Eshitaman, Abrorbek. Buyrug‘ingizni kutyapman.";
    }
}
