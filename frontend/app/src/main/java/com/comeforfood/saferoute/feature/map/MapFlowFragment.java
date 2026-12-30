package com.comeforfood.saferoute.feature.map;

import android.os.Bundle;
import android.view.*;
import android.widget.*;
import androidx.annotation.NonNull;
import androidx.lifecycle.ViewModelProvider;
import com.comeforfood.saferoute.MainActivity;
import com.comeforfood.saferoute.R;
import com.comeforfood.saferoute.SafeRouteApp;
import com.comeforfood.saferoute.databinding.FragmentFlowPageBinding;
import com.comeforfood.saferoute.feature.routing.AddressSearch;
import com.comeforfood.saferoute.feature.shared.*;
import com.comeforfood.saferoute.feature.community.CommunityFeedbackFragment;
import com.google.android.material.button.MaterialButton;
import java.util.List;

public class MapFlowFragment extends LocationAwareFragment {
    private static final int LISTED=50;
    private FragmentFlowPageBinding binding;
    private MapRoutingViewModel model;
    private MapRoutingDataSource.Request search;
    private long generation;
    public static MapFlowFragment at(String page,String id) {
        MapFlowFragment f=new MapFlowFragment();Bundle b=new Bundle();b.putString("page",page);b.putString("id",id);f.setArguments(b);return f;
    }
    @Override public View onCreateView(@NonNull LayoutInflater inflater,ViewGroup parent,Bundle saved) {
        binding=FragmentFlowPageBinding.inflate(inflater,parent,false);return binding.getRoot();
    }
    @Override public void onViewCreated(@NonNull View view,Bundle saved) {
        model=new ViewModelProvider(requireActivity()).get(MapRoutingViewModel.class);
        binding.flowBack.setOnClickListener(v->host().navigateBack());
        String page=requireArguments().getString("page","nearby");
        if("search".equals(page)) searchPage();
        else if("filters".equals(page)) filterPage();
        else if("gallery".equals(page)) {
            binding.flowTitle.setText(R.string.flow_gallery);binding.flowBody.setText(R.string.flow_gallery_empty);
        } else {
            binding.flowTitle.setText("detail".equals(page)?R.string.flow_alert_detail:R.string.flow_nearby);
            thumbs=new com.comeforfood.saferoute.feature.reports.ReportThumbs(this);
            if("detail".equals(page)) {
                model.reports().observe(getViewLifecycleOwner(),state->{binding.flowActions.removeAllViews();detail(state);});
                model.refreshReports();return;
            }
            if(origin!=null) {showNearby();return;} // Back from a report: same place, fresh list.
            binding.flowBody.setText(R.string.locating);
            useLocation(here->near(new Point(here.getLatitude(),here.getLongitude()),true));
        }
    }
    @Override protected void onNoLocation() {if("nearby".equals(requireArguments().getString("page","nearby")))near(model.mapCentre(),false);}
    private void near(Point point,boolean mine) {origin=point;aroundMe=mine;showNearby();}
    private void showNearby() {
            model.loadNearby(origin,radiusKm);
            model.nearby().observe(getViewLifecycleOwner(),state-> {
                binding.flowActions.removeAllViews();
                if(state==null||state.loading) {binding.flowBody.setText(R.string.reports_loading);return;}
                if(state.error!=null) {
                    binding.flowBody.setText(state.error==MapRoutingDataSource.Failure.NOT_CONNECTED?R.string.reports_disconnected:R.string.reports_error);
                    action(R.string.refresh,"refresh",()->model.loadNearby(origin,radiusKm));return;
                }
                if(state.data==null)return;
                // A full answer holds the newest, not the nearest: look closer until it holds them all.
                if(state.data.size()>=MapRoutingDataSource.REPORT_LIMIT&&radiusKm>0.2) {radiusKm/=2;model.loadNearby(origin,radiusKm);return;}
                List<Hazard> reports=new java.util.ArrayList<>(HazardFilter.apply(state.data,model.category(),model.verifiedOnly()));
                reports.removeIf(h->origin.metersTo(h.point)>radiusKm*1000);
                reports.sort(java.util.Comparator.comparingDouble(h->origin.metersTo(h.point)));
                String within=DisplayText.distance(requireContext(),radiusKm*1000);
                String text=reports.isEmpty()?getString(model.filtered()?R.string.nearby_empty:R.string.nearby_empty_area,within):getString(R.string.nearby_count,reports.size(),within);
                if(reports.size()>LISTED)text+=" "+getString(R.string.nearby_listed,LISTED);
                if(!aroundMe)text+="\n"+getString(R.string.nearby_from_map);
                binding.flowBody.setText(text);
                thumbs.clear();
                for(Hazard h:reports.subList(0,Math.min(LISTED,reports.size()))) row(h);
            });
    }
    private Point origin;
    private boolean aroundMe;
    private double radiusKm=5;
    private com.comeforfood.saferoute.feature.reports.ReportThumbs thumbs;
    private void row(Hazard h) {
        com.comeforfood.saferoute.databinding.ItemHazardBinding item=com.comeforfood.saferoute.databinding.ItemHazardBinding.inflate(getLayoutInflater(),binding.flowActions,false);
        item.title.setText(h.title.isEmpty()?h.type.label:h.title);
        String description=h.description.trim();
        item.type.setText(getString(HazardStyle.severityLabel(h.severity))+" · "+getString(R.string.nearby_distance,DisplayText.distance(requireContext(),origin.metersTo(h.point)))+(description.isEmpty()?"":"\n"+description));
        thumbs.show(item.thumb,h.imageUrl,h.severity,HazardStyle.verified(h));
        item.status.setText(HazardStyle.verified(h)?R.string.verified:R.string.pending);
        item.status.setTextColor(HazardStyle.statusText(requireContext(),h));
        item.status.setBackgroundTintList(android.content.res.ColorStateList.valueOf(HazardStyle.statusContainer(requireContext(),h)));
        item.getRoot().setTag(h.id);item.getRoot().setBackgroundResource(R.drawable.bg_card_rounded);
        item.getRoot().setPadding(dp(12),dp(12),dp(12),dp(12));
        item.getRoot().setOnClickListener(v->host().openFeatureFragment(com.comeforfood.saferoute.feature.reports.ReportDetailFragment.at(h.id)));
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(10);binding.flowActions.addView(item.getRoot(),p);
    }
    private void searchPage() {
        binding.flowTitle.setText(R.string.flow_search_area);
        binding.flowBody.setText(R.string.flow_search_body);

        EditText input = new EditText(requireContext());
        input.setId(R.id.areaQuery);
        input.setHint(R.string.flow_search_hint);
        input.setBackgroundResource(R.drawable.bg_soft_input);
        int padH = (int) (18 * getResources().getDisplayMetrics().density);
        int padV = (int) (14 * getResources().getDisplayMetrics().density);
        input.setPadding(padH, padV, padH, padV);
        input.setTextColor(getResources().getColor(R.color.ink));
        input.setHintTextColor(getResources().getColor(R.color.muted));
        input.setTextSize(15f);
        input.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        input.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        binding.flowActions.addView(input);

        LinearLayout results = new LinearLayout(requireContext());
        results.setOrientation(LinearLayout.VERTICAL);

        MaterialButton button = (MaterialButton) getLayoutInflater().inflate(R.layout.item_primary_button, binding.flowActions, false);
        button.setText(R.string.flow_search_action);
        button.setTag("search");
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        p.topMargin = (int) (16 * getResources().getDisplayMetrics().density);
        p.gravity = Gravity.CENTER_HORIZONTAL;
        binding.flowActions.addView(button, p);

        button.setOnClickListener(v -> {
            String query = input.getText().toString().trim();
            if (query.isEmpty()) { input.setError(getString(R.string.flow_search_hint)); return; }
            if (search != null) search.cancel();
            long request = ++generation;
            results.removeAllViews();
            binding.flowBody.setText(R.string.flow_search_loading);
            search = ((SafeRouteApp) requireActivity().getApplication()).getAddressSearch().search(query, new AddressSearch.Callback() {
                public void success(List<AddressSearch.Place> places) {
                    if (binding == null || request != generation) return;
                    binding.flowBody.setText(places.isEmpty() ? R.string.flow_search_empty : R.string.flow_search_body);
                    for (AddressSearch.Place place : places) {
                        MaterialButton choice = (MaterialButton) getLayoutInflater().inflate(R.layout.item_navigation_action, results, false);
                        choice.setText(place.label);
                        choice.setAllCaps(false);
                        results.addView(choice, new LinearLayout.LayoutParams(-1, -2));
                        choice.setOnClickListener(v2 -> host().openMapAt(place.point));
                    }
                }
                public void failure(AddressSearch.Failure failure) {
                    if (binding != null && request == generation) binding.flowBody.setText(R.string.flow_search_error);
                }
            });
        });
        binding.flowActions.addView(results);
    }
    private void filterPage() {
        binding.flowTitle.setText(R.string.filter_label);binding.flowBody.setText(R.string.filter_body);
        RadioGroup group=new RadioGroup(requireContext());HazardFilter.Category[] values=HazardFilter.Category.values();
        int[] labels={R.string.filter_all,R.string.filter_pothole,R.string.filter_cracks};
        for(int i=0;i<values.length;i++) {
            RadioButton b=new RadioButton(requireContext());b.setId(View.generateViewId());b.setText(labels[i]);
            b.setBackgroundResource(R.drawable.bg_option);b.setButtonDrawable(null);b.setMinHeight(dp(54));b.setPadding(dp(18),dp(6),dp(18),dp(6));b.setTextColor(requireContext().getColor(R.color.ink));
            RadioGroup.LayoutParams params=new RadioGroup.LayoutParams(-1,-2);params.bottomMargin=dp(8);group.addView(b,params);
            if(model.category()==values[i])b.setChecked(true);
        }
        binding.flowActions.addView(group);
        CheckBox verified=new CheckBox(requireContext());verified.setText(R.string.filter_verified);verified.setMinHeight(dp(48));verified.setChecked(model.verifiedOnly());binding.flowActions.addView(verified);
        action(R.string.filter_apply,"apply",()->{
            int index=group.indexOfChild(group.findViewById(group.getCheckedRadioButtonId()));
            model.filters(values[Math.max(0,index)],verified.isChecked());host().navigateBack();
        });
    }
    private void detail(MapRoutingViewModel.State<List<Hazard>> state) {
        Hazard found=null;
        if(state!=null&&state.data!=null)for(Hazard h:state.data)if(h.id.equals(requireArguments().getString("id"))&&h.status!=Hazard.Status.REJECTED)found=h;
        if(found==null){binding.flowBody.setText(R.string.flow_detail_missing);return;}
        Hazard h=found;
        binding.flowBody.setText(h.title+"\n\n"+h.type.label+"\n"+getString(h.status==Hazard.Status.VERIFIED?R.string.verified:R.string.pending)+"\n\n"+h.description+"\n"+h.point.format());
        action(R.string.flow_gallery,"gallery",()->host().openFeatureFragment(at("gallery",h.id)));
        action(R.string.flow_feedback,"feedback",()->{
            CommunityFeedbackFragment fragment=new CommunityFeedbackFragment();Bundle args=new Bundle();args.putString("report.id",h.id);args.putString("report.title",h.title);fragment.setArguments(args);host().openFeatureFragment(fragment);
        });
        action(R.string.go_here,"route",()->host().openRoutes(h.point));
    }
    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private MainActivity host(){return(MainActivity)requireActivity();}
    private MaterialButton action(int text,String tag,Runnable run){return action(getString(text),tag,run);}
    private MaterialButton action(String text,String tag,Runnable run) {
        MaterialButton b=(MaterialButton)getLayoutInflater().inflate("apply".equals(tag)?R.layout.item_primary_button:R.layout.item_navigation_action,binding.flowActions,false);b.setText(text);b.setTag(tag);b.setAllCaps(false);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=(int)(12*getResources().getDisplayMetrics().density);
        binding.flowActions.addView(b,p);b.setOnClickListener(v->run.run());return b;
    }
    @Override public void onDestroyView(){generation++;if(search!=null)search.cancel();search=null;binding=null;super.onDestroyView();}
}
