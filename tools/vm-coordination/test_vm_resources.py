import copy
import json
import socket
import subprocess
import types
import unittest
from unittest.mock import patch

import vm_resources as vr


class ResourcePreviewTests(unittest.TestCase):
    def setUp(self):
        self.rp=vr._load('resource_policy')
        self.cm=vr._load('capacity_math')
        self.adapters=vr._load('adapters')
        self.policy=dict(self.rp.DEFAULTS,mode='portable',automatic_workload_limits=True,
                         memory_limit_mib=637050000000)
        self.host={'total_mib':65536,'available_mib':50000,'logical_cpus':8,
                   'sampled_at':1000.0,'source':'windows_GlobalMemoryStatusEx'}
        self.cap_calls=[]
        self.network=self.enterContext(patch.object(socket,'create_connection',side_effect=AssertionError('no network')))
        self.process=self.enterContext(patch.object(subprocess,'Popen',side_effect=AssertionError('no process')))

    def cap(self,engine,kind):
        self.cap_calls.append((engine,kind))
        if engine in self.cm.SELECTORS | self.cm.WORKFLOWS:
            cap={'version':1,'engine':engine,'model_id':engine,'model_key':'reviewed-selector/'+engine,
                'config_sha256':'a'*64,'architecture_context_tokens':0,'loaded_context_tokens':0,
                'training_context_tokens':0,'kv_bytes_per_token':0,'inference_fixed_mib':512,
                'training_backend':'selector','weight_quantization':'not_applicable','weight_bytes':0,
                'sampled_at':1000.0,'source':'selector_architecture'}
        else:
            qwen=engine in self.cm.QWEN
            sha,positions,kv=self.cm.KNOWN_CONFIGS['qwen_nf4_cuda' if qwen else engine]
            cap={'version':1,'engine':engine,'model_id':'qwen3-4b-instruct-2507' if qwen else engine,
                'model_key':'local-repair/qwen3-4b-instruct-2507' if qwen else engine,
                'config_sha256':sha,'architecture_context_tokens':positions,
                'loaded_context_tokens':0 if engine=='chat_training' else 32768,
                'training_context_tokens':positions-128,'kv_bytes_per_token':kv,
                'inference_fixed_mib':6144 if qwen else 3072,
                'training_backend':'qwen_nf4_cuda' if qwen else 'gemma_fp32_cpu',
                'weight_quantization':'Q4_K_M' if qwen else 'Q8_0',
                'weight_bytes':2497278912 if qwen else 291546240 if engine=='gemma_abliterated' else 291545600,
                'sampled_at':1000.0,'source':'pinned_config_training_runtime' if engine=='chat_training'
                    else 'lmstudio_loaded_and_pinned_config' if qwen else 'pinned_config_cpu_runtime'}
        return self.cm.validate_capability(cap,engine)

    def report(self,guest=None,reader=None):
        injected=types.SimpleNamespace(settings=lambda:copy.deepcopy(self.policy),
            snapshot=lambda:copy.deepcopy(self.host),validate_settings=self.rp.validate_settings,
            validate_snapshot=self.rp.validate_snapshot,plan=self.rp.plan,digest=self.rp.digest)
        return vr.report(resource_module=injected,capability_reader=reader or self.cap,
            adapters_module=self.adapters,clock=lambda:1000.0,guest_sample=guest)

    def test_exact_large_ceiling_kept_but_budget_uses_actual_host(self):
        value=self.report()
        self.assertEqual(value['status'],'partial')
        self.assertEqual(value['ram']['configured_ceiling_mib'],637050000000)
        budget=value['inference']['local_ai']['plan']['memory_budget_mib']
        self.assertEqual(budget,(50000-8192)//256*256)
        self.policy['memory_limit_mib']=65536
        self.assertEqual(self.report()['inference']['local_ai']['plan']['memory_budget_mib'],budget)

    def test_all_viewer_choices_and_existing_webui_profiles(self):
        value=self.report()
        rows=value['routes']
        viewers=[r for r in rows if r['route'].startswith('viewer-')]
        self.assertEqual(len(viewers),36)
        self.assertEqual({r['profile'] for r in viewers},{'default','male','female'})
        self.assertEqual({r['engine'] for r in viewers},set(self.adapters.ENGINES))
        self.assertEqual({r['model'] for r in rows if r['route'].startswith('webui-')},set(self.adapters.MODELS.values()))

    def test_training_mapping_and_non_generative_fields(self):
        value=self.report()
        self.assertEqual(set(value['training']),{'chat_training','support_training','brain_training','gemma_local','gemma_abliterated','neural_tracks'})
        self.assertFalse(value['inference']['symbolic_math']['generative_token_fields_apply'])
        self.assertFalse(value['training']['brain_training']['generative_token_fields_apply'])
        self.assertTrue(value['training']['gemma_local']['generative_token_fields_apply'])

    def test_loaded_context_and_architecture_still_bound_tokens(self):
        self.host.update(total_mib=637050000000,available_mib=637050000000,logical_cpus=128)
        value=self.report()
        self.assertLessEqual(value['inference']['local_ai']['plan']['context_tokens'],32768)
        self.assertLessEqual(value['inference']['gemma_local']['plan']['context_tokens'],32768)
        self.assertLess(value['training']['chat_training']['plan']['training_sequence_tokens'],262144)

    def test_missing_guest_is_not_reported_as_measured(self):
        value=self.report()
        self.assertEqual(value['guest_telemetry_status'],'not_observed')
        self.assertIsNone(value['guest_snapshot'])
        self.assertIsNone(value['inference']['local_ai']['combined_allowance'])
        self.assertFalse(value['guest_runtime_verified'])

    def test_small_fresh_guest_only_tightens_preview(self):
        guest=dict(self.host,total_mib=20000,available_mib=18000,logical_cpus=2,source='linux_proc_meminfo')
        value=self.report(guest)
        item=value['inference']['gemma_local']
        self.assertEqual(item['status'],'host_and_guest_preview')
        self.assertEqual(item['combined_allowance']['cpu_threads'],1)
        self.assertLess(item['combined_allowance']['memory_budget_mib'],item['plan']['memory_budget_mib'])
        self.assertEqual(item['combined_allowance']['memory_budget_mib'],(18000-8192)//256*256)
        self.assertEqual(value['inference']['local_ai']['status'],'host_preview')
        self.assertIsNone(value['inference']['local_ai']['combined_allowance'])

    def test_larger_guest_never_expands_beyond_host(self):
        guest=dict(self.host,total_mib=1000000,available_mib=900000,logical_cpus=256,source='linux_proc_meminfo')
        value=self.report(guest)
        for item in value['inference'].values():
            for k,n in (item['combined_allowance'] or {}).items(): self.assertLessEqual(n,item['plan'][k])

    def test_insufficient_guest_and_stale_guest_do_not_fall_back(self):
        guest=dict(self.host,total_mib=16000,available_mib=9000,source='linux_proc_meminfo')
        value=self.report(guest)
        self.assertEqual(value['status'],'partial')
        self.assertEqual(value['inference']['gemma_local']['status'],'deferred')
        self.assertIsNone(value['inference']['local_ai']['combined_allowance'])
        guest.update(available_mib=15000,sampled_at=900)
        value=self.report(guest)
        self.assertEqual(value['guest_telemetry_status'],'unusable')
        self.assertEqual(value['status'],'partial')
        self.assertEqual(value['inference']['gemma_local']['status'],'guest_telemetry_unusable')

    def test_stale_future_or_nonfinite_host_never_calls_capabilities(self):
        for sampled in (969,1001,float('nan'),float('inf')):
            self.host['sampled_at']=sampled
            value=self.report()
            self.assertEqual(value['status'],'deferred')
            self.assertEqual(value['inference'],{})
        self.assertFalse(self.cap_calls)

    def test_stale_or_mismatched_capability_defers(self):
        def stale(engine,kind):
            return dict(self.cap(engine,kind),sampled_at=900)
        self.assertEqual(self.report(reader=stale)['status'],'deferred')
        def changed(engine,kind):
            cap=self.cap(engine,kind)
            if engine in ('local_ai','math_first'): cap['architecture_context_tokens']=999999999
            return cap
        value=self.report(reader=changed)
        self.assertEqual(value['inference']['local_ai']['status'],'deferred')
        self.assertEqual(value['inference']['gemma_local']['status'],'guest_preview_incomplete')

    def test_training_ram_preview_does_not_claim_gpu_admission(self):
        guest=dict(self.host,source='linux_proc_meminfo')
        value=self.report(guest)
        train=value['training']['chat_training']
        self.assertEqual(train['status'],'host_and_guest_preview')
        self.assertTrue(train['separate_gpu_check_required'])
        self.assertEqual(train['gpu_telemetry_status'],'not_observed')
        self.assertFalse(train['training_ready'])

    def test_invalid_enormous_configured_number_never_allocates(self):
        for ceiling in ((1<<53),float('inf'),float('nan'),True,-1):
            self.policy['memory_limit_mib']=ceiling
            value=self.report()
            self.assertEqual(value['status'],'deferred')
            self.assertIsNone(value['policy'])
        self.assertFalse(self.cap_calls)

    def test_fixed_qwen_metadata_cached_once_for_two_inference_choices(self):
        self.report()
        self.assertEqual(self.cap_calls.count(('math_first','inference')),1)
        self.assertNotIn(('local_ai','inference'),self.cap_calls)
        self.assertEqual(self.cap_calls.count(('chat_training','training')),1)

    def test_unsupported_external_models_have_no_fake_limits(self):
        value=self.report()
        self.assertEqual({r['route'] for r in value['external']},set(vr.EXTERNAL))
        self.assertTrue(all(r['status']=='unsupported_local_resource_control' and r['local_ceiling_applies_to_provider_model'] is False for r in value['external']))

    def test_settings_snapshots_and_no_side_effects(self):
        before_policy,before_host=copy.deepcopy(self.policy),copy.deepcopy(self.host)
        value=self.report()
        self.assertEqual(self.policy,before_policy); self.assertEqual(self.host,before_host)
        for key in ('admission_performed','memory_reserved','vm_started','model_inference_started','training_started','settings_changed'):
            self.assertFalse(value[key])
        self.assertFalse(self.network.called); self.assertFalse(self.process.called)
        self.assertEqual(json.loads(json.dumps(value,allow_nan=False)),value)

    def test_manual_policy_preserves_manual_caps(self):
        self.policy.update(mode='low',automatic_workload_limits=False)
        value=self.report()
        self.assertEqual(value['inference']['local_ai']['plan']['context_tokens'],1024)
        self.assertFalse(self.cap_calls)

    def test_changed_installed_catalog_is_explicitly_rejected(self):
        bad=types.SimpleNamespace(ENGINES=(*self.adapters.ENGINES,'invented'),PROFILES=self.adapters.PROFILES,MODELS=self.adapters.MODELS)
        with self.assertRaises(ValueError): vr.catalog(bad)

    def test_safe_loader_detects_changed_source_before_execution(self):
        with patch.object(vr,'PINS',dict(vr.PINS,resource_policy=('resource_policy.py','0'*64))):
            with self.assertRaisesRegex(ValueError,'changed'): vr._load('resource_policy')


if __name__=='__main__': unittest.main()
